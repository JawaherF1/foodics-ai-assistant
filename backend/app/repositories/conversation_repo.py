from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from app.core.database import Executor, Row


class ConversationRepo:
    """conversations and messages. A conversation is open while its summary is null."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def insert_conversation(
        self,
        *,
        user_id: UUID,
        restaurant_id: UUID | None,
        agent: str,
        summary: str | None = None,
        extracted_preferences: dict[str, Any] | None = None,
        created_at: datetime | None = None,
    ) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into conversations (user_id, restaurant_id, agent, summary, extracted_preferences, created_at)
            values (%s, %s, %s, %s, %s, coalesce(%s, now()))
            returning id
            """,
            (user_id, restaurant_id, agent, summary, Jsonb(extracted_preferences or {}), created_at),
        )
        return row["id"]

    async def insert_message(
        self,
        *,
        conversation_id: UUID,
        role: str,
        content: str,
        metadata: dict[str, Any],
        created_at: datetime | None = None,
    ) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into messages (conversation_id, role, content, metadata, created_at)
            values (%s, %s, %s, %s, coalesce(%s, now()))
            returning id
            """,
            (conversation_id, role, content, Jsonb(metadata), created_at),
        )
        return row["id"]

    async def get_open_for_user(self, user_id: UUID, agent: str) -> Row | None:
        return await self._executor.fetch_one(
            """
            select c.id, c.restaurant_id, c.created_at,
                   coalesce((select max(m.created_at) from messages m where m.conversation_id = c.id),
                            c.created_at) as last_activity_at
            from conversations c
            where c.user_id = %s and c.agent = %s and c.summary is null
            order by c.created_at desc
            limit 1
            """,
            (user_id, agent),
        )

    async def get_owned(self, conversation_id: UUID, user_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            "select id, restaurant_id, agent, summary from conversations where id = %s and user_id = %s",
            (conversation_id, user_id),
        )

    async def set_restaurant(self, conversation_id: UUID, restaurant_id: UUID | None) -> None:
        await self._executor.execute(
            "update conversations set restaurant_id = %s where id = %s",
            (restaurant_id, conversation_id),
        )

    async def list_messages(self, conversation_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select id, role, content, metadata, created_at from messages
            where conversation_id = %s order by created_at, id
            """,
            (conversation_id,),
        )

    async def close(self, conversation_id: UUID, summary: str, extracted_preferences: dict[str, Any]) -> bool:
        updated_rows = await self._executor.execute(
            """
            update conversations set summary = %s, extracted_preferences = %s
            where id = %s and summary is null
            """,
            (summary, Jsonb(extracted_preferences), conversation_id),
        )
        return updated_rows == 1

    async def append_trace(self, message_id: UUID, key: str, trace: dict[str, Any]) -> None:
        await self._executor.execute(
            "update messages set metadata = metadata || jsonb_build_object(%s::text, %s::jsonb) where id = %s",
            (key, Jsonb(trace), message_id),
        )

    async def list_recent_summaries(self, user_id: UUID, limit: int) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select summary, created_at from conversations
            where user_id = %s and agent = 'chat' and summary is not null
            order by created_at desc limit %s
            """,
            (user_id, limit),
        )

    async def list_idle_open(self, idle_before: datetime) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select c.id, c.user_id from conversations c
            where c.summary is null and c.agent = 'chat'
              and coalesce((select max(m.created_at) from messages m where m.conversation_id = c.id),
                           c.created_at) < %s
            """,
            (idle_before,),
        )
