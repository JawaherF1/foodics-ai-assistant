from datetime import datetime
from uuid import UUID

from app.core.database import Executor, Row


class TrendRepo:
    """trends: one row per hashtag per fetch, so growth = latest views - previous fetch."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def insert(
        self,
        *,
        country_id: UUID,
        hashtag: str,
        food_topic: str | None,
        views: int,
        rank: int | None,
        fetched_at: datetime,
    ) -> None:
        await self._executor.execute(
            """
            insert into trends (country_id, hashtag, food_topic, views, rank, fetched_at)
            values (%s, %s, %s, %s, %s, %s)
            """,
            (country_id, hashtag, food_topic, views, rank, fetched_at),
        )

    async def list_latest_for_country(self, country_id: UUID, limit: int) -> list[Row]:
        """Food trends from the latest fetch, with growth versus the previous fetch of the same hashtag."""
        return await self._executor.fetch_all(
            """
            with ranked as (
                select hashtag, food_topic, views, rank, fetched_at,
                       row_number() over (partition by hashtag order by fetched_at desc) as fetch_order
                from trends
                where country_id = %(country_id)s
            ),
            latest_fetch as (select max(fetched_at) as fetched_at from trends where country_id = %(country_id)s)
            select latest.hashtag, latest.food_topic, latest.views, latest.rank, latest.fetched_at,
                   latest.views - previous.views as growth
            from ranked latest
            left join ranked previous on previous.hashtag = latest.hashtag and previous.fetch_order = 2
            where latest.fetch_order = 1
              and latest.food_topic is not null
              and latest.fetched_at = (select fetched_at from latest_fetch)
            order by growth desc nulls last, latest.views desc
            limit %(limit)s
            """,
            {"country_id": country_id, "limit": limit},
        )
