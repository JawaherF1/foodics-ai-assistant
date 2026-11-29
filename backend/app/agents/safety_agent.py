"""Safety agent: never talks to users. Checks every chat reply before it is shown."""

import json
import logging
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from uuid import UUID

from app.core.agent_settings import load_agent_settings
from app.core.database import Database
from app.core.llm import LLMClient, LLMUnavailable
from app.core.tracing import Trace
from app.repositories.dish_repo import DishRepo
from app.services.allergy import AllergyProfile

logger = logging.getLogger(__name__)

REVIEW_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "safety_review.md"
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")
CURRENCY_WORDS = r"(?:ريال|ر\.س|جنيه|ج\.م|دينار|د\.ك|درهم|د\.إ|SAR|EGP|KWD|AED)"
PRICE_PATTERN = re.compile(
    rf"(\d+(?:\.\d+)?)\s*{CURRENCY_WORDS}|{CURRENCY_WORDS}\s*(\d+(?:\.\d+)?)", re.IGNORECASE
)
MIN_NAME_LENGTH_FOR_GROUNDING = 6
REVIEW_ISSUE_TYPES = ("pushy", "wrong_info")


@dataclass
class SafetyResult:
    shown_dish_ids: list[UUID]
    allergy_warnings: list[str]
    problems: list[str] = field(default_factory=list)


def _mentioned(reply: str, turn_dishes: dict[UUID, dict[str, Any]]) -> list[UUID]:
    return [dish_id for dish_id, row in turn_dishes.items() if row["name"] in reply]


def _allergy_warnings(shown: list[dict[str, Any]], allergy_profile: AllergyProfile) -> list[str]:
    warnings = []
    for row in shown:
        names = allergy_profile.warnings_for(row["allergen_codes"])
        if names:
            warnings.append(f"تنبيه حساسية: {row['name']} يحتوي على {'، '.join(names)}.")
    return warnings


def amounts_in(text: str) -> set[Decimal]:
    amounts = set()
    for match in re.findall(r"\d+(?:\.\d+)?", text.translate(ARABIC_DIGITS)):
        try:
            amounts.add(Decimal(match))
        except InvalidOperation:
            continue
    return amounts


def _ungrounded_prices(reply: str, shown: list[dict[str, Any]], extra_amounts: set[Decimal]) -> list[str]:
    allowed = {Decimal(str(row["price"])) for row in shown} | extra_amounts
    allowed |= {price * quantity for price in list(allowed) for quantity in range(2, 11)}
    allowed |= {Decimal(str(sum(Decimal(str(row["price"])) for row in shown)))}
    problems = []
    for match in PRICE_PATTERN.finditer(reply.translate(ARABIC_DIGITS)):
        try:
            amount = Decimal(match.group(1) or match.group(2))
        except InvalidOperation:
            continue
        if amount not in allowed:
            problems.append(f"price {amount} is not a price returned by a tool in this turn")
    return problems


async def _ungrounded_dish_names(
    database: Database, reply: str, country_id: UUID, turn_dishes: dict[UUID, dict[str, Any]], tool_text: str
) -> list[str]:
    grounded_names = {row["name"] for row in turn_dishes.values()}
    problems = []
    for row in await DishRepo(database).find_names_and_prices(country_id):
        name = row["name"]
        if name in tool_text:
            continue
        if len(name) >= MIN_NAME_LENGTH_FOR_GROUNDING and name in reply and name not in grounded_names:
            if not any(name in grounded for grounded in grounded_names):
                problems.append(f"dish '{name}' was named without a tool result in this turn")
    return problems


async def _model_review(
    database: Database, llm: LLMClient, trace: Trace, reply: str, turn_dishes: list[dict[str, Any]], tool_text: str,
    mode: str,
) -> list[str]:
    checks = REVIEW_ISSUE_TYPES if mode == "customer" else ("wrong_info",)
    settings = await load_agent_settings(database, "safety")
    tool_data = {
        "dishes": [
            {"name": row["name"], "price": str(row["price"]), "currency": row["currency"],
             "restaurant": row["restaurant_name"], "allergens": row["allergen_codes"], "available": row["is_available"]}
            for row in turn_dishes
        ],
        "other_tool_results": tool_text[:3000],
    }
    messages = [
        {"role": "system", "content": REVIEW_PROMPT_PATH.read_text(encoding="utf-8")},
        {"role": "user", "content": json.dumps(
            {"MODE": mode, "REPLY": reply, "TOOL_DATA": tool_data, "CHECKS": list(checks)}, ensure_ascii=False
        )},
    ]
    try:
        message = await llm.complete(settings, messages, trace, json_output=True)
        verdict = json.loads(message.content or "{}")
    except (LLMUnavailable, json.JSONDecodeError):
        # The code checks already ran; a reviewer outage must not block the reply.
        trace.record_error("safety review unavailable")
        return []
    if verdict.get("verdict") != "needs_fix":
        # Minor notes stay visible to the admin in the trace without delaying the reply.
        for issue in verdict.get("issues", [])[:3]:
            if isinstance(issue, dict):
                trace.record_review_note(f"{issue.get('type')}: {str(issue.get('why', ''))[:150]}")
        return []
    problems = []
    for issue in verdict.get("issues", []):
        if not isinstance(issue, dict) or issue.get("type") not in checks:
            continue
        quote = str(issue.get("quote") or "").strip()
        # An objection must point at words that are really in the reply; otherwise it is ignored.
        if len(quote) >= 3 and quote in reply:
            problems.append(f"review ({issue['type']}): \"{quote[:80]}\" - {str(issue.get('why', ''))[:120]}")
    return problems[:5]


async def check_reply(
    *,
    database: Database,
    llm: LLMClient,
    trace: Trace,
    reply: str,
    country_id: UUID,
    turn_dishes: dict[UUID, dict[str, Any]],
    allergy_profile: AllergyProfile,
    extra_allowed_amounts: set[Decimal],
    mode: str,
) -> SafetyResult:
    shown_ids = _mentioned(reply, turn_dishes)
    shown = [turn_dishes[dish_id] for dish_id in shown_ids]
    # Everything any tool returned in this turn is grounded (e.g. an owner's revenue totals).
    tool_text = "\n".join(str(call["result"]) for call in trace.tool_calls)
    allowed_amounts = extra_allowed_amounts | amounts_in(tool_text)
    problems = _ungrounded_prices(reply, list(turn_dishes.values()), allowed_amounts)
    problems += await _ungrounded_dish_names(database, reply, country_id, turn_dishes, tool_text)
    problems += await _model_review(database, llm, trace, reply, list(turn_dishes.values()), tool_text, mode)
    return SafetyResult(
        shown_dish_ids=shown_ids,
        allergy_warnings=_allergy_warnings(shown, allergy_profile),
        problems=problems,
    )
