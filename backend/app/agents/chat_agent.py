"""Chat agent: the only user-facing agent. Prompt content comes from prompts/chat_agent.md (JAWAHER's file)."""

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from uuid import UUID

from app.agents import safety_agent
from app.agents.safety_agent import ARABIC_DIGITS
from app.agents.tools import TurnState, customer_tools, owner_tools
from app.core.agent_loop import run_agent
from app.core.agent_settings import load_agent_settings
from app.core.database import Database, Row
from app.core.errors import AppError
from app.core.llm import LLMClient, LLMUnavailable
from app.core.tracing import Trace
from app.repositories.conversation_repo import ConversationRepo
from app.repositories.dish_repo import DishRepo
from app.repositories.order_repo import OrderRepo
from app.repositories.preference_repo import PreferenceRepo
from app.repositories.segment_repo import SegmentRepo
from app.repositories.trend_repo import TrendRepo
from app.repositories.user_repo import UserRepo
from app.schemas.auth import SessionUser
from app.services.allergy import AllergyProfile, load_allergy_profile
from app.services.segments import segment_key

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
CHAT_PROMPT_PATH = PROMPTS_DIR / "chat_agent.md"
FALLBACK_REPLY = "عذرًا، لم أتمكن من الرد الآن. حاول مرة أخرى بعد قليل."
HISTORY_LIMIT = 20
CONTEXT_TREND_LIMIT = 5
NUMBER_PATTERN = re.compile(r"\d+(?:\.\d+)?")
# A number the customer wrote counts as an allowed amount only next to a currency or budget word
# ("40 ريال", "ميزانيتي 40", "under 40"), so a random number in a message cannot launder a price.
_CURRENCY = r"(?:ريال|ر\.س|جنيه|دينار|درهم|SAR|EGP|KWD|AED)"
BUDGET_NUMBER_PATTERN = re.compile(
    rf"(?:{_CURRENCY}|ميزاني\w*|حد\s*أقصى|أقل\s*من|اقل\s*من|تحت|budget|under|below|max)\W{{0,3}}(\d+(?:\.\d+)?)"
    rf"|(\d+(?:\.\d+)?)\s*{_CURRENCY}",
    re.IGNORECASE,
)


@dataclass
class ChatTurnResult:
    reply: str
    shown_dish_ids: list[UUID]
    allergy_warnings: list[str]
    state: TurnState
    trace: Trace
    is_fallback: bool = False
    problems: list[str] = field(default_factory=list)


REPORT_SECTION_HEADING = "# Customer report update"
LEADING_COMMENT = re.compile(r"^\s*<!--.*?-->\s*", re.S)


def prompt_version(prompt: str) -> str:
    return hashlib.sha256(prompt.encode()).hexdigest()[:12]


def split_prompt(prompt: str) -> tuple[str, str | None]:
    """chat_agent.md holds the chat prompt and, after REPORT_SECTION_HEADING, the instructions for the
    end-of-conversation report update (sent as a separate call). The leading HTML comment is for
    editors only and is not sent to the model."""
    body = LEADING_COMMENT.sub("", prompt, count=1)
    if REPORT_SECTION_HEADING not in body:
        return body.strip(), None
    chat_part, report_part = body.split(REPORT_SECTION_HEADING, 1)
    return chat_part.rstrip().removesuffix("---").rstrip(), (REPORT_SECTION_HEADING + report_part).strip()


def read_chat_prompt() -> tuple[str, str]:
    """Returns (prompt file content, version). The version is a content hash, so every trace names the exact prompt."""
    if not CHAT_PROMPT_PATH.is_file():
        raise AppError(503, "assistant_not_ready", "المساعد غير جاهز بعد.")
    prompt = CHAT_PROMPT_PATH.read_text(encoding="utf-8")
    return prompt, prompt_version(prompt)


def _bullets(lines: list[str]) -> str:
    return "\n".join(f"- {line}" for line in lines) if lines else "(none)"


def fill_placeholders(prompt: str, context: dict[str, Any]) -> str:
    """Fills the {placeholders} of chat_agent.md from the conversation context."""
    restaurant = context.get("current_restaurant") or context.get("restaurant")
    values = {
        "mode": context["mode"],
        "today": date.today().isoformat(),
        "country_code": context["country"]["code"] or "",
        "currency": context["country"]["currency"] or "",
        "current_restaurant": restaurant["name"] if restaurant else "(none)",
        "active_preferences": _bullets([f"{row['type']}: {row['value']}" for row in context.get("active_preferences", [])]),
        "customer_report": context.get("customer_report") or "(empty)",
        "segment_report": context.get("segment_report") or "(none)",
        "trends": _bullets([f"{row['food_topic']} (growth {row['growth'] if row['growth'] is not None else 'n/a'})"
                            for row in context.get("trends", [])]),
    }
    for key, value in values.items():
        prompt = prompt.replace("{" + key + "}", str(value))
    return prompt


def _amounts_in(texts: list[str]) -> set[Decimal]:
    amounts: set[Decimal] = set()
    for text in texts:
        for match in NUMBER_PATTERN.findall(text):
            try:
                amounts.add(Decimal(match))
            except InvalidOperation:
                continue
    return amounts


def _budget_amounts_in(texts: list[str]) -> set[Decimal]:
    amounts: set[Decimal] = set()
    for text in texts:
        for before_number, after_number in BUDGET_NUMBER_PATTERN.findall(text.translate(ARABIC_DIGITS)):
            try:
                amounts.add(Decimal(before_number or after_number))
            except InvalidOperation:
                continue
    return amounts


async def _customer_context(
    database: Database, user: SessionUser, restaurant: Row | None, summaries_count: int
) -> tuple[dict[str, Any], set[Decimal]]:
    preferences = await PreferenceRepo(database).list_active(user.id)
    profile = await UserRepo(database).get_ai_profile(user.id)
    key = segment_key(user.country_code, user.gender, user.birth_date)
    cart = await OrderRepo(database).get_cart(user.id)
    summaries = await ConversationRepo(database).list_recent_summaries(user.id, summaries_count) if summaries_count else []
    trends = await TrendRepo(database).list_latest_for_country(user.country_id, CONTEXT_TREND_LIMIT)
    context = {
        "mode": "customer",
        "customer_name": user.full_name,
        "country": {"code": user.country_code, "name": user.country_name, "currency": user.currency},
        "current_restaurant": {"id": str(restaurant["id"]), "name": restaurant["name"]} if restaurant else None,
        "cart_restaurant": cart["restaurant_name"] if cart else None,
        "active_preferences": [{"type": row["type"], "value": row["value"]} for row in preferences],
        "customer_report": profile["ai_profile"] if profile else "",
        "segment_report": await SegmentRepo(database).get_report(key) if key else None,
        "recent_conversation_summaries": [row["summary"] for row in summaries],
        "trends": [{"food_topic": row["food_topic"], "growth": row["growth"]} for row in trends],
    }
    budget_amounts = _amounts_in([row["value"] for row in preferences if row["type"] == "budget"])
    return context, budget_amounts


async def _owner_context(database: Database, user: SessionUser, restaurant: Row) -> dict[str, Any]:
    trends = await TrendRepo(database).list_latest_for_country(restaurant["country_id"], CONTEXT_TREND_LIMIT)
    return {
        "mode": "restaurant_owner",
        "owner_name": user.full_name,
        "restaurant": {"id": str(restaurant["id"]), "name": restaurant["name"], "cuisine": restaurant["cuisine_name"]},
        "current_restaurant": {"id": str(restaurant["id"]), "name": restaurant["name"]},
        "country": {"code": restaurant["country_code"], "currency": restaurant["currency"]},
        "trends": [{"food_topic": row["food_topic"], "growth": row["growth"]} for row in trends],
    }


def _history_messages(history: list[Row]) -> list[dict[str, Any]]:
    return [{"role": row["role"], "content": row["content"]} for row in history[-HISTORY_LIMIT:]]


async def run_turn(
    *,
    database: Database,
    llm: LLMClient,
    user: SessionUser,
    history: list[Row],
    user_text: str,
    restaurant: Row | None,
    prompt_override: str | None = None,
) -> ChatTurnResult:
    """prompt_override is used only by the locked evaluator, so a candidate prompt can be tested
    without changing the file real customers are served from."""
    if prompt_override is None:
        prompt_file, version = read_chat_prompt()
    else:
        prompt_file, version = prompt_override, prompt_version(prompt_override)
    prompt, _ = split_prompt(prompt_file)
    trace = Trace(prompt_version=version)
    state = TurnState()
    settings = await load_agent_settings(database, "chat")

    if user.role == "restaurant":
        context = await _owner_context(database, user, restaurant)
        allergy_profile = AllergyProfile({})
        country_id = restaurant["country_id"]
        extra_amounts: set[Decimal] = set()
        tools = owner_tools(database, restaurant["id"], country_id, state)
    else:
        context, extra_amounts = await _customer_context(database, user, restaurant, settings.summaries_count)
        allergy_profile = await load_allergy_profile(database, user)
        country_id = user.country_id
        allergen_codes = [row["code"] for row in await DishRepo(database).list_allergens()]
        tools = customer_tools(database, user, allergy_profile, state, allergen_codes)

    if "{mode}" in prompt:
        # The prompt carries its own placeholders; only send what it has no placeholder for.
        system_prompt = fill_placeholders(prompt, context)
        extra = {key: context[key] for key in ("cart_restaurant", "recent_conversation_summaries") if context.get(key)}
        context_message = "SESSION\n" + json.dumps(extra, ensure_ascii=False, default=str) if extra else None
    else:
        system_prompt = prompt
        context_message = "CONTEXT\n" + json.dumps(context, ensure_ascii=False, default=str)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        *([{"role": "system", "content": context_message}] if context_message else []),
        *_history_messages(history),
        {"role": "user", "content": user_text},
    ]

    try:
        reply = await run_agent(llm, settings, messages, tools, trace)
        # Budget amounts the user wrote themselves (e.g. "under 40 riyals") are not invented by the assistant.
        extra_amounts |= _budget_amounts_in([row["content"] for row in history if row["role"] == "user"] + [user_text])
        cart = await OrderRepo(database).get_cart(user.id) if user.role == "customer" else None
        if cart:
            extra_amounts |= _amounts_in([str(row["unit_price"] * row["quantity"]) for row in await OrderRepo(database).list_items(cart["id"])])
        safety = await safety_agent.check_reply(
            database=database, llm=llm, trace=trace, reply=reply, country_id=country_id,
            turn_dishes=state.dishes, allergy_profile=allergy_profile, extra_allowed_amounts=extra_amounts,
            mode=context["mode"],
        )
        if safety.problems:
            for problem in safety.problems:
                trace.record_safety_rejection(problem)
            messages.append({"role": "assistant", "content": reply})
            messages.append(
                {
                    "role": "system",
                    "content": "SAFETY REVIEW: your reply was rejected for these reasons:\n- "
                    + "\n- ".join(safety.problems)
                    + "\nRewrite the reply. Use only dishes, prices and ingredients returned by tools in this turn.",
                }
            )
            reply = await run_agent(llm, settings, messages, tools, trace)
            safety = await safety_agent.check_reply(
                database=database, llm=llm, trace=trace, reply=reply, country_id=country_id,
                turn_dishes=state.dishes, allergy_profile=allergy_profile, extra_allowed_amounts=extra_amounts,
            mode=context["mode"],
            )
            for problem in safety.problems:
                trace.record_safety_rejection(f"after correction: {problem}")
    except LLMUnavailable:
        return ChatTurnResult(
            reply=FALLBACK_REPLY, shown_dish_ids=[], allergy_warnings=[], state=state, trace=trace, is_fallback=True
        )

    return ChatTurnResult(
        reply=reply,
        shown_dish_ids=safety.shown_dish_ids,
        allergy_warnings=safety.allergy_warnings,
        state=state,
        trace=trace,
        problems=safety.problems,
    )
