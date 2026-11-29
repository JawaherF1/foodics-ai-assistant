from decimal import Decimal

from app.core.database import Executor, Row


class SettingsRepo:
    """agent_settings (decision D3)."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def get(self, agent: str) -> Row | None:
        return await self._executor.fetch_one(
            """
            select agent, model, temperature, top_p, max_tokens, summaries_count, updated_by, updated_at
            from agent_settings where agent = %s
            """,
            (agent,),
        )

    async def list_all(self) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select agent, model, temperature, top_p, max_tokens, summaries_count, updated_by, updated_at
            from agent_settings order by agent
            """
        )

    async def insert_default(self, agent: str, model: str, max_tokens: int, summaries_count: int) -> None:
        await self._executor.execute(
            """
            insert into agent_settings (agent, model, max_tokens, summaries_count, updated_by)
            values (%s, %s, %s, %s, 'admin')
            on conflict (agent) do nothing
            """,
            (agent, model, max_tokens, summaries_count),
        )

    async def update(
        self,
        *,
        agent: str,
        model: str,
        temperature: Decimal | None,
        top_p: Decimal | None,
        max_tokens: int | None,
        summaries_count: int,
        updated_by: str,
    ) -> bool:
        updated_rows = await self._executor.execute(
            """
            update agent_settings
            set model = %s, temperature = %s, top_p = %s, max_tokens = %s, summaries_count = %s,
                updated_by = %s, updated_at = now()
            where agent = %s
            """,
            (model, temperature, top_p, max_tokens, summaries_count, updated_by, agent),
        )
        return updated_rows == 1
