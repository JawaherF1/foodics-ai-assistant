"""Admin <-> manager chat (decision D4: conversations.agent = 'manager'). Read-only tools."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.agents import manager_agent
from app.core.agent_loop import Tool, run_agent
from app.core.agent_settings import load_agent_settings
from app.core.database import Database
from app.core.llm import LLMClient, LLMUnavailable
from app.core.tracing import Trace
from app.repositories.conversation_repo import ConversationRepo
from app.repositories.settings_repo import SettingsRepo
from app.repositories.trace_repo import TraceRepo
from app.schemas.auth import SessionUser
from app.schemas.chat import ChatHistory, ChatHistoryMessage

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "manager_chat.md"
FALLBACK_REPLY = "تعذّر الرد الآن. حاول مرة أخرى بعد قليل."
HISTORY_LIMIT = 20


def _tools(database: Database) -> list[Tool]:
    async def get_overview(arguments: dict[str, Any]) -> Any:
        since = datetime.now(timezone.utc) - timedelta(days=min(int(arguments.get("days") or 7), 90))
        traces = TraceRepo(database)
        return {"summary": await traces.summary(since), "daily": await traces.daily(since), "orders": await traces.business(since)}

    async def get_results(arguments: dict[str, Any]) -> Any:
        return {"results": manager_agent.read_results(min(int(arguments.get("limit") or 10), 50))}

    async def get_latest_report(_: dict[str, Any]) -> Any:
        reports = manager_agent.list_reports(1)
        return reports[0] if reports else {"report": None}

    async def get_agent_settings(_: dict[str, Any]) -> Any:
        return {"agents": await SettingsRepo(database).list_all()}

    return [
        Tool("get_overview", "Trace statistics (latency, tokens, cost, safety, errors) and orders for the last N days.",
             {"type": "object", "properties": {"days": {"type": "integer", "minimum": 1, "maximum": 90}}}, get_overview),
        Tool("get_results", "Recent rows of results.tsv (one row per manager experiment).",
             {"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 50}}}, get_results),
        Tool("get_latest_report", "The latest manager cycle report.", {"type": "object", "properties": {}}, get_latest_report),
        Tool("get_agent_settings", "Current model settings per agent.", {"type": "object", "properties": {}}, get_agent_settings),
    ]


async def send(database: Database, llm: LLMClient, admin: SessionUser, content: str) -> ChatHistory:
    conversations = ConversationRepo(database)
    conversation = await conversations.get_open_for_user(admin.id, "manager")
    conversation_id = conversation["id"] if conversation else await conversations.insert_conversation(
        user_id=admin.id, restaurant_id=None, agent="manager"
    )
    history = await conversations.list_messages(conversation_id)
    await conversations.insert_message(conversation_id=conversation_id, role="user", content=content, metadata={})

    trace = Trace()
    messages = [
        {"role": "system", "content": PROMPT_PATH.read_text(encoding="utf-8")},
        *[{"role": row["role"], "content": row["content"]} for row in history[-HISTORY_LIMIT:]],
        {"role": "user", "content": content},
    ]
    try:
        reply = await run_agent(llm, await load_agent_settings(database, "manager"), messages, _tools(database), trace)
        is_fallback = False
    except LLMUnavailable:
        reply, is_fallback = FALLBACK_REPLY, True
    await conversations.insert_message(
        conversation_id=conversation_id, role="assistant", content=reply,
        metadata={**trace.to_metadata(), "is_fallback": is_fallback},
    )
    return await history_for(database, admin)


async def history_for(database: Database, admin: SessionUser) -> ChatHistory:
    conversation = await ConversationRepo(database).get_open_for_user(admin.id, "manager")
    if conversation is None:
        return ChatHistory(conversation_id=None, messages=[])
    rows = await ConversationRepo(database).list_messages(conversation["id"])
    return ChatHistory(
        conversation_id=conversation["id"],
        messages=[ChatHistoryMessage(role=row["role"], content=row["content"], created_at=row["created_at"],
                                     dishes=[], allergy_warnings=[]) for row in rows],
    )


async def new_chat(database: Database, admin: SessionUser) -> ChatHistory:
    conversation = await ConversationRepo(database).get_open_for_user(admin.id, "manager")
    if conversation:
        await ConversationRepo(database).close(conversation["id"], "محادثة الأدمن مع المدير.", {})
    return ChatHistory(conversation_id=None, messages=[])
