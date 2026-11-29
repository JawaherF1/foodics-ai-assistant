from uuid import UUID

from app.core.database import Executor, Row


class RestaurantRepo:
    """countries, cuisines, restaurants, categories."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def upsert_country(self, code: str, name: str, currency: str) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into countries (code, name, currency) values (%s, %s, %s)
            on conflict (code) do update set name = excluded.name, currency = excluded.currency
            returning id
            """,
            (code, name, currency),
        )
        return row["id"]

    async def upsert_cuisine(self, name: str, icon: str | None) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into cuisines (name, icon) values (%s, %s)
            on conflict (name) do update set icon = excluded.icon
            returning id
            """,
            (name, icon),
        )
        return row["id"]

    async def find_restaurant_id(self, name: str, country_id: UUID) -> UUID | None:
        row = await self._executor.fetch_one(
            "select id from restaurants where name = %s and country_id = %s",
            (name, country_id),
        )
        return row["id"] if row else None

    async def insert_restaurant(
        self, name: str, cuisine_id: UUID, country_id: UUID, logo_url: str | None
    ) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into restaurants (name, cuisine_id, country_id, logo_url)
            values (%s, %s, %s, %s)
            returning id
            """,
            (name, cuisine_id, country_id, logo_url),
        )
        return row["id"]

    async def upsert_category(self, restaurant_id: UUID, name: str, sort_order: int) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into categories (restaurant_id, name, sort_order) values (%s, %s, %s)
            on conflict (restaurant_id, name) do update set sort_order = excluded.sort_order
            returning id
            """,
            (restaurant_id, name, sort_order),
        )
        return row["id"]

    async def list_countries(self) -> list[Row]:
        return await self._executor.fetch_all("select id, code, name, currency from countries order by name")

    async def list_cuisines_in_country(self, country_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select distinct cu.id, cu.name, cu.icon
            from cuisines cu
            join restaurants r on r.cuisine_id = cu.id
            where r.country_id = %s
            order by cu.name
            """,
            (country_id,),
        )

    async def list_in_country(
        self, country_id: UUID, cuisine_id: UUID | None = None, only_restaurant_id: UUID | None = None
    ) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select r.id, r.name, r.logo_url, cu.id as cuisine_id, cu.name as cuisine_name, cu.icon as cuisine_icon
            from restaurants r
            join cuisines cu on cu.id = r.cuisine_id
            where r.country_id = %(country_id)s
              and (%(cuisine_id)s::uuid is null or r.cuisine_id = %(cuisine_id)s::uuid)
              and (%(only_restaurant_id)s::uuid is null or r.id = %(only_restaurant_id)s::uuid)
            order by r.name
            """,
            {"country_id": country_id, "cuisine_id": cuisine_id, "only_restaurant_id": only_restaurant_id},
        )

    async def get_in_country(self, restaurant_id: UUID, country_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            """
            select r.id, r.name, r.logo_url, r.country_id, cu.id as cuisine_id, cu.name as cuisine_name,
                   cu.icon as cuisine_icon, c.currency
            from restaurants r
            join cuisines cu on cu.id = r.cuisine_id
            join countries c on c.id = r.country_id
            where r.id = %s and r.country_id = %s
            """,
            (restaurant_id, country_id),
        )

    async def get_by_id(self, restaurant_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            """
            select r.id, r.name, r.logo_url, r.country_id, c.code as country_code, c.currency,
                   cu.name as cuisine_name
            from restaurants r
            join countries c on c.id = r.country_id
            join cuisines cu on cu.id = r.cuisine_id
            where r.id = %s
            """,
            (restaurant_id,),
        )

    async def list_categories(self, restaurant_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            "select id, name, sort_order from categories where restaurant_id = %s order by sort_order, name",
            (restaurant_id,),
        )

    async def list_all_cuisines(self) -> list[Row]:
        return await self._executor.fetch_all("select id, name, icon from cuisines order by name")

    async def list_all_for_admin(self) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select r.id, r.name, r.logo_url, c.code as country_code, cu.name as cuisine_name,
                   (select count(*) from dishes d where d.restaurant_id = r.id) as dish_count,
                   (select count(*) from orders o where o.restaurant_id = r.id and o.status <> 'cart') as order_count,
                   coalesce((select array_agg(u.email order by u.email) from users u where u.restaurant_id = r.id), '{}')
                       as owner_emails
            from restaurants r
            join countries c on c.id = r.country_id
            join cuisines cu on cu.id = r.cuisine_id
            order by c.code, r.name
            """
        )

    async def has_orders(self, restaurant_id: UUID) -> bool:
        row = await self._executor.fetch_one(
            "select exists (select 1 from orders where restaurant_id = %s) as has_orders", (restaurant_id,)
        )
        return row["has_orders"]

    async def delete(self, restaurant_id: UUID) -> bool:
        """Deletes the restaurant with its owner accounts (their conversations cascade)."""
        await self._executor.execute("update conversations set restaurant_id = null where restaurant_id = %s", (restaurant_id,))
        await self._executor.execute("delete from users where restaurant_id = %s and role = 'restaurant'", (restaurant_id,))
        deleted_rows = await self._executor.execute("delete from restaurants where id = %s", (restaurant_id,))
        return deleted_rows == 1
