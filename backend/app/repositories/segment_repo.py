from uuid import UUID

from app.core.database import Executor, Row


class SegmentRepo:
    """segment_insights: one plain-text report per country|gender|age band."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def get_report(self, segment_key: str) -> str | None:
        row = await self._executor.fetch_one(
            "select report from segment_insights where segment_key = %s", (segment_key,)
        )
        return row["report"] if row and row["report"] else None

    async def upsert(self, *, segment_key: str, country_id: UUID, gender: str, age_band: str, report: str) -> None:
        await self._executor.execute(
            """
            insert into segment_insights (segment_key, country_id, gender, age_band, report, updated_at)
            values (%s, %s, %s, %s, %s, now())
            on conflict (segment_key) do update set report = excluded.report, updated_at = now()
            """,
            (segment_key, country_id, gender, age_band, report),
        )

    async def list_segment_material(self) -> list[Row]:
        """Per customer: segment fields, report and ordered dishes. Input for the nightly job."""
        return await self._executor.fetch_all(
            """
            select u.id, c.id as country_id, c.code as country_code, u.gender, u.birth_date, u.ai_profile,
                   coalesce((select json_agg(json_build_object('dish', oi.dish_name, 'quantity', oi.quantity,
                                                               'restaurant', r.name))
                             from orders o join order_items oi on oi.order_id = o.id
                             join restaurants r on r.id = o.restaurant_id
                             where o.user_id = u.id and o.status <> 'cart'), '[]') as ordered,
                   coalesce((select json_agg(cv.summary) from conversations cv
                             where cv.user_id = u.id and cv.summary is not null and cv.agent = 'chat'), '[]')
                       as conversation_summaries
            from users u join countries c on c.id = u.country_id
            where u.role = 'customer' and u.gender is not null and u.birth_date is not null
              and u.email not like '%%@eval.local'
            """
        )
