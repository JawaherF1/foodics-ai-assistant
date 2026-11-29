from datetime import datetime
from uuid import UUID

from app.core.database import Executor, Row

SINGLE_VALUE_TYPES = ("budget", "diet")


class PreferenceRepo:
    """user_preferences. Rows are never deleted: a change deactivates the old row and inserts a new one."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def insert(
        self,
        *,
        user_id: UUID,
        preference_type: str,
        value: str,
        allergen_id: UUID | None,
        ingredient_id: UUID | None,
        source: str,
        is_active: bool,
        created_at: datetime | None = None,
    ) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into user_preferences (user_id, type, value, allergen_id, ingredient_id,
                                          source, is_active, created_at)
            values (%s, %s, %s, %s, %s, %s, %s, coalesce(%s, now()))
            returning id
            """,
            (user_id, preference_type, value, allergen_id, ingredient_id, source, is_active, created_at),
        )
        return row["id"]

    async def list_active(self, user_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select p.id, p.type, p.value, p.source, p.created_at, p.allergen_id,
                   a.code as allergen_code, a.name as allergen_name, a.icon as allergen_icon
            from user_preferences p
            left join allergens a on a.id = p.allergen_id
            where p.user_id = %s and p.is_active
            order by p.type, p.created_at
            """,
            (user_id,),
        )

    async def list_active_allergen_ids(self, user_id: UUID) -> list[UUID]:
        rows = await self._executor.fetch_all(
            """
            select distinct allergen_id from user_preferences
            where user_id = %s and is_active and type = 'allergy' and allergen_id is not null
            """,
            (user_id,),
        )
        return [row["allergen_id"] for row in rows]

    async def has_active_allergy(self, user_id: UUID, allergen_id: UUID) -> bool:
        row = await self._executor.fetch_one(
            """
            select 1 as found from user_preferences
            where user_id = %s and is_active and type = 'allergy' and allergen_id = %s
            """,
            (user_id, allergen_id),
        )
        return row is not None

    async def deactivate(self, preference_id: UUID, user_id: UUID) -> bool:
        updated_rows = await self._executor.execute(
            "update user_preferences set is_active = false where id = %s and user_id = %s and is_active",
            (preference_id, user_id),
        )
        return updated_rows == 1

    async def deactivate_superseded(self, user_id: UUID, preference_type: str, value: str) -> int:
        """Deactivates the active rows a new preference replaces: any budget/diet row for single-value
        types, or a like/dislike row about the same thing."""
        if preference_type in SINGLE_VALUE_TYPES:
            return await self._executor.execute(
                "update user_preferences set is_active = false where user_id = %s and is_active and type = %s",
                (user_id, preference_type),
            )
        return await self._executor.execute(
            """
            update user_preferences set is_active = false
            where user_id = %s and is_active and type in ('like', 'dislike') and lower(value) = lower(%s)
            """,
            (user_id, value),
        )

    async def aggregate_for_restaurant_customers(self, restaurant_id: UUID) -> list[Row]:
        """Counts of active preferences among customers who ordered from the restaurant (no user data)."""
        return await self._executor.fetch_all(
            """
            select p.type, coalesce(a.name, p.value) as value, count(distinct p.user_id) as customers
            from user_preferences p
            left join allergens a on a.id = p.allergen_id
            where p.is_active
              and p.type in ('allergy', 'like', 'dislike', 'diet')
              and p.user_id in (select o.user_id from orders o
                                where o.restaurant_id = %s and o.status <> 'cart')
            group by p.type, coalesce(a.name, p.value)
            order by customers desc, p.type
            limit 30
            """,
            (restaurant_id,),
        )
