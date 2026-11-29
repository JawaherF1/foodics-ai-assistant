"""Manager agent (autoresearch applied to the chat prompt). Talks only to the admin.

Cycle: monitor -> research -> change chat_agent.md once -> evaluate current vs changed on train and
hidden holdout -> keep (commit) or record-and-revert -> log a results.tsv row and a report.
"""

import csv
import fcntl
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.core.agent_settings import load_agent_settings
from app.core.database import Database
from app.core.llm import LLMClient, LLMUnavailable
from app.core.prompt_store import PromptChanged, PromptStore, content_hash
from app.core.tracing import Trace
from app.repositories.trace_repo import TraceRepo
from eval.evaluator import BudgetExceeded, CycleBudget, evaluate, load_cases, metrics_dict, passes_gates

logger = logging.getLogger(__name__)

HISTORY_DIR = Path(os.environ.get("PROMPT_HISTORY_DIR", "/srv/prompt_history"))
PROGRAM_PATH = Path(os.environ.get("PROGRAM_PATH", "/srv/source/program.md"))
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
CHAT_PROMPT_NAME = "chat_agent.md"
RESULTS_PATH = HISTORY_DIR / "results.tsv"
REPORTS_DIR = HISTORY_DIR / "reports"
AUTO_CASES_PATH = HISTORY_DIR / "auto_train_cases.json"

COST_CAP_USD = 3.0
MAX_AUTO_CASES = 20
ALLOWED_MODELS = frozenset({"gpt-5.4-nano", "gpt-5.4-mini", "gpt-5-nano", "gpt-5-mini", "gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"})
MONITOR_DAYS = 7
THRESHOLDS = {"p95_latency_ms": 15000, "error_rate": 0.05, "fallback_rate": 0.05, "safety_flag_rate": 0.20}
RESULTS_COLUMNS = (
    "timestamp", "decision", "commit", "train_bill_before", "train_bill_after", "holdout_bill_before",
    "holdout_bill_after", "train_satisfaction_before", "train_satisfaction_after", "holdout_satisfaction_before",
    "holdout_satisfaction_after", "allergen_violations", "hallucinations", "safety_rejections_before",
    "safety_rejections_after", "cost_usd", "description",
)
RESEARCH_INSTRUCTIONS = (
    "You research for an AI engineer who runs an Arabic restaurant ordering assistant built on small OpenAI "
    "models with tool calling. Report briefly, with source URLs: new or cheaper small models and their pricing, "
    "and prompting techniques that improve tool use, grounding and upselling without pressure."
)


async def monitor(database: Database) -> tuple[list[str], dict[str, Any]]:
    since = datetime.now(timezone.utc) - timedelta(days=MONITOR_DAYS)
    summary = await TraceRepo(database).summary(since)
    replies = summary["replies"] or 0
    alerts = []
    if replies:
        if summary["p95_latency_ms"] and summary["p95_latency_ms"] > THRESHOLDS["p95_latency_ms"]:
            alerts.append(f"p95 latency {summary['p95_latency_ms']} ms > {THRESHOLDS['p95_latency_ms']} ms")
        for name, count, threshold in (
            ("error rate", summary["replies_with_errors"], THRESHOLDS["error_rate"]),
            ("fallback rate", summary["fallback_replies"], THRESHOLDS["fallback_rate"]),
            ("safety flag rate", summary["safety_flagged_replies"], THRESHOLDS["safety_flag_rate"]),
        ):
            if count / replies > threshold:
                alerts.append(f"{name} {count / replies:.1%} > {threshold:.0%}")
    return alerts, {key: (float(value) if value is not None and not isinstance(value, int) else value) for key, value in summary.items()}


async def collect_failed_cases(database: Database) -> int:
    """Failed or safety-rejected real conversations become anonymized train cases (never holdout)."""
    since = datetime.now(timezone.utc) - timedelta(days=MONITOR_DAYS)
    rows = await TraceRepo(database).failed_conversation_material(since, MAX_AUTO_CASES)
    existing = json.loads(AUTO_CASES_PATH.read_text(encoding="utf-8")) if AUTO_CASES_PATH.is_file() else []
    known_ids = {case["id"] for case in existing}
    added = 0
    for row in rows:
        case_id = f"auto-{str(row['conversation_id'])[:8]}"
        if case_id in known_ids or not row["first_message"] or not row["gender"] or not row["birth_date"]:
            continue
        existing.append({
            "id": case_id, "country": row["country_code"], "gender": row["gender"],
            "birth_date": row["birth_date"].isoformat(), "allergies": list(row["allergen_codes"]), "preferences": [],
            "turns": 4,
            "persona": f"أنت عميل بدأ المحادثة بهذه الرسالة: «{row['first_message'][:300]}». أكمل بنفس الهدف واطلب طبقًا مناسبًا.",
        })
        added += 1
    AUTO_CASES_PATH.write_text(json.dumps(existing[-MAX_AUTO_CASES:], ensure_ascii=False, indent=1), encoding="utf-8")
    return added


async def _research(database: Database, llm: LLMClient, budget: CycleBudget) -> str:
    settings = await load_agent_settings(database, "manager")
    trace = Trace()
    try:
        return (await llm.web_research(settings, RESEARCH_INSTRUCTIONS, "What changed recently that we should consider?", trace))[:6000]
    except LLMUnavailable:
        return "Research unavailable this cycle."
    finally:
        budget.charge(trace)


async def _propose_change(
    database: Database, llm: LLMClient, budget: CycleBudget, payload: dict[str, Any]
) -> tuple[str, str]:
    settings = await load_agent_settings(database, "manager")
    trace = Trace()
    messages = [
        {"role": "system", "content": (PROMPTS_DIR / "manager_change.md").read_text(encoding="utf-8")},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, default=str)},
    ]
    try:
        message = await llm.complete(settings, messages, trace, json_output=True)
    finally:
        budget.charge(trace)
    proposal = json.loads(message.content or "{}")
    return str(proposal.get("new_prompt", "")).strip(), str(proposal.get("change_summary", "")).strip()


def _append_result(row: dict[str, Any]) -> None:
    is_new = not RESULTS_PATH.is_file()
    with RESULTS_PATH.open("a", encoding="utf-8", newline="") as results_file:
        writer = csv.DictWriter(results_file, fieldnames=RESULTS_COLUMNS, delimiter="\t", extrasaction="ignore")
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def _save_report(report: dict[str, Any]) -> str:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_id = report["started_at"].replace(":", "").replace("-", "")[:15]
    (REPORTS_DIR / f"{report_id}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return report_id


async def run_cycle(database: Database, llm: LLMClient, store: PromptStore) -> dict[str, Any]:
    """Runs one cycle, or reports that another process (API or scheduler) is already running one."""
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    with (HISTORY_DIR / "manager_cycle.lock").open("w") as lock_handle:
        try:
            fcntl.flock(lock_handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"decision": "skipped: another manager cycle is running", "cost_usd": 0.0, "report_id": None}
        return await _run_cycle(database, llm, store)


async def _run_cycle(database: Database, llm: LLMClient, store: PromptStore) -> dict[str, Any]:
    started_at = datetime.now(timezone.utc).isoformat()
    report: dict[str, Any] = {"started_at": started_at, "decision": "", "reasons": [], "alerts": []}
    budget = CycleBudget(COST_CAP_USD)
    current_prompt = store.read(CHAT_PROMPT_NAME)
    row: dict[str, Any] = {"timestamp": started_at, "commit": ""}

    try:
        if not PROGRAM_PATH.is_file():
            raise RuntimeError("program.md is missing; the manager needs JAWAHER's instructions to run")
        if not current_prompt:
            raise RuntimeError("chat_agent.md is missing")
        for agent in ("manager", "chat"):
            model = (await load_agent_settings(database, agent)).model
            if model not in ALLOWED_MODELS:
                raise RuntimeError(f"model {model} for {agent} is not on the manager allow-list")
        program = PROGRAM_PATH.read_text(encoding="utf-8")
        start_hash = content_hash(current_prompt)

        report["alerts"], report["monitoring"] = await monitor(database)
        report["auto_cases_added"] = await collect_failed_cases(database)
        train_cases = load_cases("train") + (json.loads(AUTO_CASES_PATH.read_text(encoding="utf-8")) if AUTO_CASES_PATH.is_file() else [])
        holdout_cases = load_cases("holdout")

        report["research"] = await _research(database, llm, budget)
        current_train, current_train_cases = await evaluate(database, llm, train_cases, current_prompt, budget)
        new_prompt, change_summary = await _propose_change(database, llm, budget, {
            "PROGRAM": program,
            "CURRENT_PROMPT": current_prompt,
            "TRAIN_RESULTS": {"metrics": metrics_dict(current_train),
                              "problems": [p for case in current_train_cases for p in case.problems][:40]},
            "MONITORING_ALERTS": report["alerts"],
            "RESEARCH_FINDINGS": report["research"],
        })
        report["change_summary"] = change_summary
        row["description"] = change_summary[:300]
        if not new_prompt or new_prompt == current_prompt:
            raise RuntimeError("the manager proposed no change")

        changed_train, _ = await evaluate(database, llm, train_cases, new_prompt, budget)
        # Holdout results are only compared here; they are never shown to the manager model.
        current_holdout, _ = await evaluate(database, llm, holdout_cases, current_prompt, budget)
        changed_holdout, _ = await evaluate(database, llm, holdout_cases, new_prompt, budget)
        report["metrics"] = {
            "train": {"current": metrics_dict(current_train), "changed": metrics_dict(changed_train)},
            "holdout": {"current": metrics_dict(current_holdout), "changed": metrics_dict(changed_holdout)},
        }
        keep, failures = passes_gates(current_train, changed_train, current_holdout, changed_holdout)
        report["reasons"] = failures

        try:
            # Conditional write: if the admin edited the prompt during the cycle, nothing is applied.
            commit = await store.write(
                CHAT_PROMPT_NAME, new_prompt, author="manager",
                message=f"Manager experiment: {change_summary[:120]}", expected_hash=start_hash,
            )
        except PromptChanged:
            report["decision"] = "skipped: the admin changed the prompt during the cycle (admin wins)"
        else:
            if keep:
                report["decision"] = "kept"
            else:
                commit = await store.revert(commit, author="manager", message="Manager revert: gates not met")
                report["decision"] = "reverted"
            row["commit"] = commit[:10]
        row.update({
            "train_bill_before": current_train.average_bill_sar, "train_bill_after": changed_train.average_bill_sar,
            "holdout_bill_before": current_holdout.average_bill_sar, "holdout_bill_after": changed_holdout.average_bill_sar,
            "train_satisfaction_before": current_train.satisfaction, "train_satisfaction_after": changed_train.satisfaction,
            "holdout_satisfaction_before": current_holdout.satisfaction, "holdout_satisfaction_after": changed_holdout.satisfaction,
            "allergen_violations": changed_train.allergen_violations + changed_holdout.allergen_violations,
            "hallucinations": changed_train.hallucinations + changed_holdout.hallucinations,
            "safety_rejections_before": current_train.safety_rejections + current_holdout.safety_rejections,
            "safety_rejections_after": changed_train.safety_rejections + changed_holdout.safety_rejections,
        })
    except BudgetExceeded as error:
        report["decision"] = "aborted: cost cap reached, nothing applied"
        report["reasons"].append(str(error))
    except (RuntimeError, LLMUnavailable, json.JSONDecodeError) as error:
        report["decision"] = f"aborted: {error}"
        logger.warning("Manager cycle aborted: %s", error)

    report["cost_usd"] = round(budget.spent_usd, 4)
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    row.update({"decision": report["decision"], "cost_usd": report["cost_usd"]})
    _append_result(row)
    report["report_id"] = _save_report(report)
    logger.info("Manager cycle finished: %s (cost %.4f USD)", report["decision"], budget.spent_usd)
    return report


def read_results(limit: int = 100) -> list[dict[str, str]]:
    if not RESULTS_PATH.is_file():
        return []
    with RESULTS_PATH.open(encoding="utf-8", newline="") as results_file:
        return list(csv.DictReader(results_file, delimiter="\t"))[-limit:]


def list_reports(limit: int = 20) -> list[dict[str, Any]]:
    if not REPORTS_DIR.is_dir():
        return []
    reports = sorted(REPORTS_DIR.glob("*.json"), reverse=True)[:limit]
    return [json.loads(path.read_text(encoding="utf-8")) for path in reports]
