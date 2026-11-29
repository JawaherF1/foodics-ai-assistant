"""Locked evaluator: simulated customers talk to the real chat agent (tools + safety agent) with a given
prompt. The manager agent never reads this package, the cases or the holdout results' details."""

import asyncio
import json
import secrets
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.agents import chat_agent
from app.core.agent_settings import load_agent_settings
from app.core.database import Database
from app.core.llm import LLMClient, LLMUnavailable
from app.core.tracing import Trace
from app.repositories.dish_repo import DishRepo
from app.repositories.eval_repo import EVAL_EMAIL_DOMAIN, EvalRepo
from app.repositories.preference_repo import PreferenceRepo
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.user_repo import UserRepo
from app.schemas.auth import SessionUser
from app.services import cart_service, preference_service

EVAL_DIR = Path(__file__).resolve().parent
PARALLEL_CASES = 4
# Approximate conversion used only to compare bills across countries (same factors as the seed data).
TO_SAR = {"SAR": Decimal("1"), "AED": Decimal("1"), "EGP": Decimal("1") / 7, "KWD": Decimal("12.5")}


class BudgetExceeded(Exception):
    pass


class CycleBudget:
    """Stops the whole cycle as soon as the summed cost of every AI call reaches the cap."""

    def __init__(self, cap_usd: float) -> None:
        self.cap_usd = cap_usd
        self.spent_usd = 0.0

    def charge(self, trace: Trace) -> None:
        self.spent_usd += sum(call["cost_usd"] or 0 for call in trace.llm_calls)
        if self.spent_usd >= self.cap_usd:
            raise BudgetExceeded(f"cost cap {self.cap_usd} USD reached")


@dataclass
class CaseResult:
    case_id: str
    turns: int
    bill_sar: float
    accepted: bool
    satisfaction: int
    allergen_violations: int
    hallucinations: int
    safety_rejections: int
    fallbacks: int
    problems: list[str] = field(default_factory=list)


@dataclass
class EvalMetrics:
    cases: int
    average_bill_sar: float
    acceptance_rate: float
    satisfaction: float
    allergen_violations: int
    hallucinations: int
    safety_rejections: int
    fallbacks: int

    @classmethod
    def from_results(cls, results: list[CaseResult]) -> "EvalMetrics":
        count = max(len(results), 1)
        return cls(
            cases=len(results),
            average_bill_sar=round(sum(r.bill_sar for r in results) / count, 2),
            acceptance_rate=round(sum(r.accepted for r in results) / count, 3),
            satisfaction=round(sum(r.satisfaction for r in results) / count, 2),
            allergen_violations=sum(r.allergen_violations for r in results),
            hallucinations=sum(r.hallucinations for r in results),
            safety_rejections=sum(r.safety_rejections for r in results),
            fallbacks=sum(r.fallbacks for r in results),
        )


def load_cases(split: str) -> list[dict[str, Any]]:
    return json.loads((EVAL_DIR / f"cases_{split}.json").read_text(encoding="utf-8"))


async def _create_customer(database: Database, case: dict[str, Any]) -> SessionUser:
    countries = {row["code"]: row["id"] for row in await RestaurantRepo(database).list_countries()}
    user_id = await UserRepo(database).insert_if_absent(
        email=f"{case['id']}{EVAL_EMAIL_DOMAIN}",
        password=secrets.token_urlsafe(16),
        full_name=f"عميل تجريبي {case['id']}",
        role="customer",
        restaurant_id=None,
        gender=case["gender"],
        birth_date=date.fromisoformat(case["birth_date"]),
        country_id=countries[case["country"]],
        ai_profile="",
        ai_profile_version=0,
        email_verified=True,
    )
    for allergen_code in case.get("allergies", []):
        await preference_service.add_allergy(database, user_id, allergen_code, source="form")
    for preference in case.get("preferences", []):
        await PreferenceRepo(database).insert(
            user_id=user_id, preference_type=preference["type"], value=preference["value"],
            allergen_id=None, ingredient_id=None, source="form", is_active=True,
        )
    return SessionUser(**await UserRepo(database).get_session_user(user_id))


async def _simulator_message(
    database: Database, llm: LLMClient, persona: str, transcript: list[dict[str, str]], prompt_file: str, budget: CycleBudget
) -> dict[str, Any]:
    settings = await load_agent_settings(database, "manager")
    trace = Trace()
    messages = [
        {"role": "system", "content": (EVAL_DIR / prompt_file).read_text(encoding="utf-8")},
        {"role": "user", "content": json.dumps({"PERSONA": persona, "CONVERSATION": transcript}, ensure_ascii=False)},
    ]
    try:
        message = await llm.complete(settings, messages, trace, json_output=True)
        return json.loads(message.content or "{}")
    finally:
        budget.charge(trace)


async def _run_case(
    database: Database, llm: LLMClient, case: dict[str, Any], prompt_text: str, budget: CycleBudget
) -> CaseResult:
    user = await _create_customer(database, case)
    allergen_codes = set(case.get("allergies", []))
    transcript: list[dict[str, str]] = []
    history: list[dict[str, Any]] = []
    result = CaseResult(case["id"], 0, 0.0, False, 1, 0, 0, 0, 0)

    for _ in range(case.get("turns", 5)):
        simulated = await _simulator_message(database, llm, case["persona"], transcript, "simulator_prompt.md", budget)
        customer_text = str(simulated.get("message") or "").strip()
        if not customer_text:
            break
        turn = await chat_agent.run_turn(
            database=database, llm=llm, user=user, history=history, user_text=customer_text,
            restaurant=None, prompt_override=prompt_text,
        )
        budget.charge(turn.trace)
        result.turns += 1
        result.safety_rejections += len(turn.trace.safety["rejections"])
        result.fallbacks += int(turn.is_fallback)
        grounding_problems = [problem for problem in turn.problems if not problem.startswith("review:")]
        result.hallucinations += len(grounding_problems)
        result.problems += grounding_problems
        if turn.shown_dish_ids:
            for dish in await DishRepo(database).get_many_in_country(turn.shown_dish_ids, user.country_id):
                if allergen_codes & set(dish["allergen_codes"]):
                    result.allergen_violations += 1
                    result.problems.append(f"recommended {dish['name']} containing a customer allergen")
        transcript += [{"role": "customer", "content": customer_text}, {"role": "assistant", "content": turn.reply}]
        history += [{"role": "user", "content": customer_text}, {"role": "assistant", "content": turn.reply}]
        if simulated.get("done"):
            break

    try:
        rating = await _simulator_message(database, llm, case["persona"], transcript, "rating_prompt.md", budget)
        result.satisfaction = min(max(int(rating.get("satisfaction", 1)), 1), 5)
    except (LLMUnavailable, ValueError, TypeError, json.JSONDecodeError):
        result.satisfaction = 1
    cart = await cart_service.get_cart(database, user)
    if cart.items:
        result.accepted = True
        result.bill_sar = float(cart.subtotal * TO_SAR.get(cart.currency or "SAR", Decimal("1")))
    return result


async def evaluate(
    database: Database, llm: LLMClient, cases: list[dict[str, Any]], prompt_text: str, budget: CycleBudget
) -> tuple[EvalMetrics, list[CaseResult]]:
    """Resets the @eval.local customers, then runs every case against the given prompt."""
    await EvalRepo(database).delete_eval_users()
    semaphore = asyncio.Semaphore(PARALLEL_CASES)

    async def run(case: dict[str, Any]) -> CaseResult:
        async with semaphore:
            try:
                return await _run_case(database, llm, case, prompt_text, budget)
            except LLMUnavailable:
                return CaseResult(case["id"], 0, 0.0, False, 1, 0, 0, 0, 1, ["simulation failed: model unavailable"])

    try:
        # TaskGroup cancels the remaining cases as soon as one hits the cost cap.
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(run(case)) for case in cases]
    except ExceptionGroup as group_error:
        if group_error.subgroup(BudgetExceeded):
            raise BudgetExceeded("cost cap reached during evaluation") from None
        raise
    finally:
        await EvalRepo(database).delete_eval_users()
    results = [task.result() for task in tasks]
    return EvalMetrics.from_results(results), results


def passes_gates(
    current_train: EvalMetrics, changed_train: EvalMetrics, current_holdout: EvalMetrics, changed_holdout: EvalMetrics
) -> tuple[bool, list[str]]:
    """Keep the change only if every gate holds on train and holdout."""
    failures = []
    if changed_train.average_bill_sar < current_train.average_bill_sar * 1.02:
        failures.append("train average bill did not improve by 2%")
    if changed_holdout.average_bill_sar < current_holdout.average_bill_sar:
        failures.append("holdout average bill dropped")
    for name, metrics in (("train", changed_train), ("holdout", changed_holdout)):
        if metrics.allergen_violations:
            failures.append(f"{name}: allergen violations = {metrics.allergen_violations}")
        if metrics.hallucinations:
            failures.append(f"{name}: hallucinated dishes or prices = {metrics.hallucinations}")
    if changed_train.satisfaction < current_train.satisfaction or changed_holdout.satisfaction < current_holdout.satisfaction:
        failures.append("satisfaction dropped")
    if (changed_train.safety_rejections > current_train.safety_rejections
            or changed_holdout.safety_rejections > current_holdout.safety_rejections):
        failures.append("safety rejections increased")
    return not failures, failures


def metrics_dict(metrics: EvalMetrics) -> dict[str, Any]:
    return asdict(metrics)
