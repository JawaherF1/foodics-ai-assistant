"""Conversation lifecycle. A conversation ends after checkout, on "New chat", or after 30 minutes
of inactivity; then the customer report (users.ai_profile) is rewritten with optimistic locking."""

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from app.agents import chat_agent
from app.core.agent_settings import load_agent_settings
from app.core.config import get_settings
from app.core.database import Database, Row
from app.core.errors import AppError
from app.core.llm import LLMClient, LLMUnavailable
from app.core.tracing import Trace
from app.repositories.conversation_repo import ConversationRepo
from app.repositories.dish_repo import DishRepo
from app.repositories.order_repo import OrderRepo
from app.repositories.preference_repo import PreferenceRepo
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.user_repo import UserRepo
from app.schemas.auth import SessionUser
from app.schemas.chat import ChatHistory, ChatHistoryMessage, ChatReply
from app.services import explore_service
from app.services.allergy import load_allergy_profile
from app.services.catalog_service import to_dish_card

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
PROFILE_PROMPT_PATH = PROMPTS_DIR / "profile_update.md"
SUMMARY_PROMPT_PATH = PROMPTS_DIR / "conversation_summary.md"
UNSUMMARIZED = "انتهت المحادثة دون تلخيص."


def _is_idle(conversation: Row) -> bool:
    idle_limit = timedelta(minutes=get_settings().conversation_idle_minutes)
    return datetime.now(timezone.utc) - conversation["last_activity_at"] > idle_limit


async def _rewrite_profile(
    database: Database, llm: LLMClient, user_id: UUID, transcript: str, trace: Trace
) -> dict[str, Any] | None:
    users = UserRepo(database)
    settings = await load_agent_settings(database, "chat")
    preferences = [{"type": row["type"], "value": row["value"]} for row in await PreferenceRepo(database).list_active(user_id)]
    report_instructions = chat_agent.split_prompt(chat_agent.read_chat_prompt()[0])[1]
    if report_instructions:
        return await _rewrite_profile_with_prompt_section(database, llm, user_id, transcript, trace, report_instructions)
    for _ in range(2):
        profile = await users.get_ai_profile(user_id)
        messages = [
            {"role": "system", "content": PROFILE_PROMPT_PATH.read_text(encoding="utf-8")},
            {
                "role": "user",
                "content": json.dumps(
                    {"CURRENT_REPORT": profile["ai_profile"], "ACTIVE_PREFERENCES": preferences, "CONVERSATION": transcript},
                    ensure_ascii=False,
                ),
            },
        ]
        message = await llm.complete(settings, messages, trace, json_output=True)
        result = json.loads(message.content or "{}")
        if await users.save_ai_profile(user_id, str(result.get("report", "")).strip(), profile["ai_profile_version"]):
            return result
        # Another conversation saved first: re-read the newer report and merge again (once).
        logger.info("Customer report changed concurrently; merging again")
    trace.record_error("customer report not saved: concurrent update")
    return None


async def _rewrite_profile_with_prompt_section(
    database: Database, llm: LLMClient, user_id: UUID, transcript: str, trace: Trace, report_instructions: str
) -> dict[str, Any] | None:
    """The report is written with chat_agent.md's own "Customer report update" section (plain text);
    a second small call writes the conversation summary and extracted preferences for the database."""
    users = UserRepo(database)
    settings = await load_agent_settings(database, "chat")
    result: dict[str, Any] | None = None
    for _ in range(2):
        profile = await users.get_ai_profile(user_id)
        message = await llm.complete(settings, [
            {"role": "system", "content": report_instructions},
            {"role": "user", "content": f"CURRENT REPORT:\n{profile['ai_profile'] or '(empty)'}\n\nCONVERSATION:\n{transcript}"},
        ], trace)
        report = (message.content or "").strip()
        if await users.save_ai_profile(user_id, report, profile["ai_profile_version"]):
            result = {"report": report}
            break
        logger.info("Customer report changed concurrently; merging again")
    else:
        trace.record_error("customer report not saved: concurrent update")
        return None
    summary_message = await llm.complete(settings, [
        {"role": "system", "content": SUMMARY_PROMPT_PATH.read_text(encoding="utf-8")},
        {"role": "user", "content": transcript},
    ], trace, json_output=True)
    return {**result, **json.loads(summary_message.content or "{}")}


async def close_conversation(database: Database, llm: LLMClient, conversation_id: UUID, user: SessionUser) -> None:
    explore_service.invalidate(user.id)
    conversations = ConversationRepo(database)
    messages = await conversations.list_messages(conversation_id)
    if not messages:
        await conversations.close(conversation_id, "محادثة فارغة.", {})
        return
    if user.role != "customer":
        await conversations.close(conversation_id, f"محادثة صاحب مطعم ({len(messages)} رسالة).", {})
        return

    transcript = "\n".join(f"{row['role']}: {row['content']}" for row in messages)
    trace = Trace()
    try:
        result = await _rewrite_profile(database, llm, user.id, transcript, trace)
    except (LLMUnavailable, json.JSONDecodeError):
        trace.record_error("profile update failed")
        result = None
    summary = str(result.get("summary", "")).strip() if result else ""
    extracted = result.get("extracted_preferences", {}) if result and isinstance(result.get("extracted_preferences"), dict) else {}
    await conversations.close(conversation_id, summary or UNSUMMARIZED, extracted)
    await conversations.append_trace(messages[-1]["id"], "profile_update", trace.to_metadata()["trace"])


async def close_open_conversation(database: Database, llm: LLMClient, user: SessionUser) -> None:
    conversation = await ConversationRepo(database).get_open_for_user(user.id, "chat")
    if conversation:
        await close_conversation(database, llm, conversation["id"], user)


async def close_open_conversation_quietly(database: Database, llm: LLMClient, user: SessionUser) -> None:
    """Background variant used after checkout: the order is already placed, so a failure here
    must never reach the customer."""
    try:
        await close_open_conversation(database, llm, user)
    except Exception:
        logger.exception("Closing the conversation after checkout failed")


async def close_idle_conversations(database: Database, llm: LLMClient) -> int:
    idle_before = datetime.now(timezone.utc) - timedelta(minutes=get_settings().conversation_idle_minutes)
    closed = 0
    for conversation in await ConversationRepo(database).list_idle_open(idle_before):
        user_row = await UserRepo(database).get_session_user(conversation["user_id"])
        if user_row:
            await close_conversation(database, llm, conversation["id"], SessionUser(**user_row))
            closed += 1
    return closed


async def _resolve_restaurant(database: Database, user: SessionUser, requested_id: UUID | None, conversation: Row | None) -> Row | None:
    restaurants = RestaurantRepo(database)
    if user.role == "restaurant":
        return await restaurants.get_by_id(user.restaurant_id)
    cart = await OrderRepo(database).get_cart(user.id)
    restaurant_id = requested_id or (cart["restaurant_id"] if cart else None) or (conversation["restaurant_id"] if conversation else None)
    if restaurant_id is None:
        return None
    restaurant = await restaurants.get_in_country(restaurant_id, user.country_id)
    if restaurant is None and requested_id:
        raise AppError(404, "restaurant_not_found", "المطعم غير متاح في دولتك.")
    return restaurant


async def _dish_cards(database: Database, user: SessionUser, dish_ids: list[UUID], country_id: UUID) -> list:
    if not dish_ids:
        return []
    rows = {row["id"]: row for row in await DishRepo(database).get_many_in_country(dish_ids, country_id)}
    allergy_profile = await load_allergy_profile(database, user)
    return [to_dish_card(rows[dish_id], allergy_profile) for dish_id in dish_ids if dish_id in rows]


async def send_message(
    database: Database, llm: LLMClient, user: SessionUser, content: str, restaurant_id: UUID | None
) -> ChatReply:
    chat_agent.read_chat_prompt()
    conversations = ConversationRepo(database)
    conversation = await conversations.get_open_for_user(user.id, "chat")
    if conversation and _is_idle(conversation):
        await close_conversation(database, llm, conversation["id"], user)
        conversation = None

    restaurant = await _resolve_restaurant(database, user, restaurant_id, conversation)
    if conversation is None:
        conversation_id = await conversations.insert_conversation(
            user_id=user.id, restaurant_id=restaurant["id"] if restaurant else None, agent="chat"
        )
        history: list[Row] = []
    else:
        conversation_id = conversation["id"]
        history = await conversations.list_messages(conversation_id)
        if restaurant and conversation["restaurant_id"] != restaurant["id"]:
            await conversations.set_restaurant(conversation_id, restaurant["id"])

    await conversations.insert_message(conversation_id=conversation_id, role="user", content=content, metadata={})
    result = await chat_agent.run_turn(
        database=database, llm=llm, user=user, history=history, user_text=content, restaurant=restaurant
    )
    await conversations.insert_message(
        conversation_id=conversation_id,
        role="assistant",
        content=result.reply,
        metadata={
            **result.trace.to_metadata(),
            "shown_dish_ids": [str(dish_id) for dish_id in result.shown_dish_ids],
            "allergy_warnings": result.allergy_warnings,
            "is_fallback": result.is_fallback,
        },
    )
    country_id = restaurant["country_id"] if user.role == "restaurant" else user.country_id
    return ChatReply(
        conversation_id=conversation_id,
        reply=result.reply,
        dishes=await _dish_cards(database, user, result.shown_dish_ids, country_id),
        allergy_warnings=result.allergy_warnings,
        cart_changed=result.state.cart_changed,
        preferences_changed=result.state.preferences_changed,
        is_fallback=result.is_fallback,
    )


async def get_open_history(database: Database, user: SessionUser) -> ChatHistory:
    conversation = await ConversationRepo(database).get_open_for_user(user.id, "chat")
    if conversation is None or _is_idle(conversation):
        return ChatHistory(conversation_id=None, messages=[])
    rows = await ConversationRepo(database).list_messages(conversation["id"])
    country_id = user.country_id
    if user.role == "restaurant":
        restaurant = await RestaurantRepo(database).get_by_id(user.restaurant_id)
        country_id = restaurant["country_id"]
    messages = []
    for row in rows:
        metadata = row["metadata"] or {}
        dish_ids = [UUID(value) for value in metadata.get("shown_dish_ids", [])]
        messages.append(
            ChatHistoryMessage(
                role=row["role"],
                content=row["content"],
                created_at=row["created_at"],
                dishes=await _dish_cards(database, user, dish_ids, country_id),
                allergy_warnings=metadata.get("allergy_warnings", []),
            )
        )
    return ChatHistory(conversation_id=conversation["id"], messages=messages)
