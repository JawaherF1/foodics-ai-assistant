from decimal import Decimal
from uuid import UUID

from psycopg import sql

from app.core.database import Executor, Row

DISH_COLUMNS = sql.SQL("""
    d.id, d.name, d.description, d.price, d.image_url, d.is_vegetarian, d.spice_level,
    d.allows_modification, d.is_available, d.restaurant_id, r.name as restaurant_name,
    r.logo_url as restaurant_logo_url, cat.name as category_name, c.currency,
    coalesce((select array_agg(a.code order by a.code)
              from dish_allergens da join allergens a on a.id = da.allergen_id
              where da.dish_id = d.id), '{}') as allergen_codes
""")

DISH_JOINS = sql.SQL("""
    from dishes d
    join restaurants r on r.id = d.restaurant_id
    join countries c on c.id = r.country_id
    join categories cat on cat.id = d.category_id
""")


class DishRepo:
    """dishes, ingredients, allergens and the links between them."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def upsert_allergen(self, code: str, name: str, icon: str | None) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into allergens (code, name, icon) values (%s, %s, %s)
            on conflict (code) do update set name = excluded.name, icon = excluded.icon
            returning id
            """,
            (code, name, icon),
        )
        return row["id"]

    async def upsert_ingredient(self, name: str) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into ingredients (name) values (%s)
            on conflict (name) do update set name = excluded.name
            returning id
            """,
            (name,),
        )
        return row["id"]

    async def link_ingredient_allergen(self, ingredient_id: UUID, allergen_id: UUID) -> None:
        await self._executor.execute(
            """
            insert into ingredient_allergens (ingredient_id, allergen_id) values (%s, %s)
            on conflict do nothing
            """,
            (ingredient_id, allergen_id),
        )

    async def find_dish_id(self, restaurant_id: UUID, name: str) -> UUID | None:
        row = await self._executor.fetch_one(
            "select id from dishes where restaurant_id = %s and name = %s",
            (restaurant_id, name),
        )
        return row["id"] if row else None

    async def insert_dish(
        self,
        *,
        restaurant_id: UUID,
        category_id: UUID,
        name: str,
        description: str | None,
        price: Decimal,
        image_url: str | None,
        is_vegetarian: bool,
        spice_level: int,
        allows_modification: bool,
        is_available: bool,
    ) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into dishes (restaurant_id, category_id, name, description, price, image_url,
                                is_vegetarian, spice_level, allows_modification, is_available)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            returning id
            """,
            (
                restaurant_id,
                category_id,
                name,
                description,
                price,
                image_url,
                is_vegetarian,
                spice_level,
                allows_modification,
                is_available,
            ),
        )
        return row["id"]

    async def link_dish_ingredient(self, dish_id: UUID, ingredient_id: UUID, is_removable: bool) -> None:
        await self._executor.execute(
            """
            insert into dish_ingredients (dish_id, ingredient_id, is_removable) values (%s, %s, %s)
            on conflict do nothing
            """,
            (dish_id, ingredient_id, is_removable),
        )

    async def list_allergens(self) -> list[Row]:
        return await self._executor.fetch_all("select id, code, name, icon from allergens order by name")

    async def find_allergen_by_code(self, code: str) -> Row | None:
        return await self._executor.fetch_one("select id, code, name from allergens where code = %s", (code,))

    async def list_menu(self, restaurant_id: UUID, country_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            sql.SQL("""
            select {columns}, cat.sort_order as category_sort_order
            {joins}
            where d.restaurant_id = %s and r.country_id = %s
            order by cat.sort_order, cat.name, d.name
            """).format(columns=DISH_COLUMNS, joins=DISH_JOINS),
            (restaurant_id, country_id),
        )

    async def get_in_country(self, dish_id: UUID, country_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            sql.SQL("""
            select {columns},
                   coalesce((select json_agg(json_build_object('name', i.name, 'is_removable', di.is_removable)
                                             order by i.name)
                             from dish_ingredients di join ingredients i on i.id = di.ingredient_id
                             where di.dish_id = d.id), '[]') as ingredients
            {joins}
            where d.id = %s and r.country_id = %s
            """).format(columns=DISH_COLUMNS, joins=DISH_JOINS),
            (dish_id, country_id),
        )

    async def get_many_in_country(self, dish_ids: list[UUID], country_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            sql.SQL("""
            select {columns}
            {joins}
            where d.id = any(%s) and r.country_id = %s
            """).format(columns=DISH_COLUMNS, joins=DISH_JOINS),
            (dish_ids, country_id),
        )

    async def search(
        self,
        *,
        country_id: UUID,
        restaurant_id: UUID | None,
        text_query: str | None,
        category_query: str | None,
        is_vegetarian: bool | None,
        min_spice_level: int | None,
        max_spice_level: int | None,
        max_price: Decimal | None,
        exclude_allergen_ids: list[UUID],
        limit: int,
    ) -> list[Row]:
        return await self._executor.fetch_all(
            sql.SQL("""
            select {columns}
            {joins}
            where r.country_id = %(country_id)s
              and d.is_available
              and (%(restaurant_id)s::uuid is null or d.restaurant_id = %(restaurant_id)s::uuid)
              and (%(text_query)s::text is null
                   or d.name ilike '%%' || %(text_query)s || '%%'
                   or d.description ilike '%%' || %(text_query)s || '%%'
                   or cat.name ilike '%%' || %(text_query)s || '%%'
                   or r.name ilike '%%' || %(text_query)s || '%%')
              and (%(category_query)s::text is null or cat.name ilike '%%' || %(category_query)s || '%%')
              and (%(is_vegetarian)s::boolean is null or d.is_vegetarian = %(is_vegetarian)s::boolean)
              and (%(min_spice_level)s::int is null or d.spice_level >= %(min_spice_level)s::int)
              and (%(max_spice_level)s::int is null or d.spice_level <= %(max_spice_level)s::int)
              and (%(max_price)s::numeric is null or d.price <= %(max_price)s::numeric)
              and not exists (select 1 from dish_allergens da
                              where da.dish_id = d.id and da.allergen_id = any(%(exclude_allergen_ids)s::uuid[]))
            order by d.price
            limit %(limit)s
            """).format(columns=DISH_COLUMNS, joins=DISH_JOINS),
            {
                "country_id": country_id,
                "restaurant_id": restaurant_id,
                "text_query": text_query,
                "category_query": category_query,
                "is_vegetarian": is_vegetarian,
                "min_spice_level": min_spice_level,
                "max_spice_level": max_spice_level,
                "max_price": max_price,
                "exclude_allergen_ids": exclude_allergen_ids,
                "limit": limit,
            },
        )

    async def find_allergen_conflicts(self, dish_ids: list[UUID], allergen_ids: list[UUID]) -> list[Row]:
        """Each (dish, allergen) where the dish carries one of the given allergens."""
        return await self._executor.fetch_all(
            """
            select da.dish_id, d.name as dish_name, a.id as allergen_id, a.code as allergen_code,
                   a.name as allergen_name
            from dish_allergens da
            join dishes d on d.id = da.dish_id
            join allergens a on a.id = da.allergen_id
            where da.dish_id = any(%s) and da.allergen_id = any(%s)
            order by d.name, a.name
            """,
            (dish_ids, allergen_ids),
        )

    async def list_removable_allergen_ingredients(self, dish_id: UUID, allergen_ids: list[UUID]) -> list[Row]:
        """Removable ingredients of a dish that carry one of the given allergens, and whether
        every ingredient carrying that allergen is removable."""
        return await self._executor.fetch_all(
            """
            select i.name as ingredient_name, di.is_removable
            from dish_ingredients di
            join ingredients i on i.id = di.ingredient_id
            join ingredient_allergens ia on ia.ingredient_id = di.ingredient_id
            where di.dish_id = %s and ia.allergen_id = any(%s)
            group by i.name, di.is_removable
            order by i.name
            """,
            (dish_id, allergen_ids),
        )

    async def find_names_and_prices(self, country_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select d.id, d.name, d.price
            from dishes d join restaurants r on r.id = d.restaurant_id
            where r.country_id = %s
            """,
            (country_id,),
        )

    async def list_for_restaurant(self, restaurant_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            sql.SQL("""
            select {columns}
            {joins}
            where d.restaurant_id = %s
            order by cat.sort_order, d.name
            """).format(columns=DISH_COLUMNS, joins=DISH_JOINS),
            (restaurant_id,),
        )

    async def set_availability(self, dish_id: UUID, restaurant_id: UUID, is_available: bool) -> bool:
        updated_rows = await self._executor.execute(
            "update dishes set is_available = %s where id = %s and restaurant_id = %s",
            (is_available, dish_id, restaurant_id),
        )
        return updated_rows == 1

    async def explore_candidates(
        self,
        *,
        country_id: UUID,
        exclude_allergen_ids: list[UUID],
        exclude_dish_names: list[str],
        preferred_restaurant_ids: list[UUID],
        limit: int,
    ) -> list[Row]:
        """Available dishes in the country without the customer's allergens: usual restaurants first,
        then the most ordered dishes, then a random mix so new dishes get a chance."""
        return await self._executor.fetch_all(
            sql.SQL("""
            select {columns},
                   d.restaurant_id = any(%(preferred)s::uuid[]) as from_usual_restaurant,
                   (select coalesce(sum(oi.quantity), 0) from order_items oi join orders o on o.id = oi.order_id
                    where oi.dish_id = d.id and o.status <> 'cart') as times_ordered
            {joins}
            where r.country_id = %(country_id)s
              and d.is_available
              and not (d.name = any(%(exclude_names)s::text[]))
              and not exists (select 1 from dish_allergens da
                              where da.dish_id = d.id and da.allergen_id = any(%(exclude_allergens)s::uuid[]))
            order by from_usual_restaurant desc, times_ordered desc, random()
            limit %(limit)s
            """).format(columns=DISH_COLUMNS, joins=DISH_JOINS),
            {
                "country_id": country_id,
                "preferred": preferred_restaurant_ids,
                "exclude_names": exclude_dish_names,
                "exclude_allergens": exclude_allergen_ids,
                "limit": limit,
            },
        )

    async def list_external_image_urls(self, url_prefix: str) -> list[str]:
        rows = await self._executor.fetch_all(
            """
            select image_url as url from dishes where image_url like %(prefix)s
            union
            select logo_url from restaurants where logo_url like %(prefix)s
            """,
            {"prefix": url_prefix + "%"},
        )
        return [row["url"] for row in rows]

    async def replace_image_url(self, old_url: str, new_url: str) -> int:
        dishes = await self._executor.execute("update dishes set image_url = %s where image_url = %s", (new_url, old_url))
        logos = await self._executor.execute("update restaurants set logo_url = %s where logo_url = %s", (new_url, old_url))
        return dishes + logos

    async def list_ingredients_with_allergens(self) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select i.name, coalesce(array_agg(a.code order by a.code) filter (where a.code is not null), '{}') as allergen_codes
            from ingredients i
            left join ingredient_allergens ia on ia.ingredient_id = i.id
            left join allergens a on a.id = ia.allergen_id
            group by i.name order by i.name
            """
        )

    async def update_dish(
        self,
        *,
        dish_id: UUID,
        restaurant_id: UUID,
        category_id: UUID,
        name: str,
        description: str | None,
        price: Decimal,
        image_url: str | None,
        is_vegetarian: bool,
        spice_level: int,
        allows_modification: bool,
    ) -> bool:
        updated_rows = await self._executor.execute(
            """
            update dishes set category_id = %s, name = %s, description = %s, price = %s, image_url = %s,
                              is_vegetarian = %s, spice_level = %s, allows_modification = %s
            where id = %s and restaurant_id = %s
            """,
            (category_id, name, description, price, image_url, is_vegetarian, spice_level, allows_modification,
             dish_id, restaurant_id),
        )
        return updated_rows == 1

    async def clear_dish_ingredients(self, dish_id: UUID) -> None:
        await self._executor.execute("delete from dish_ingredients where dish_id = %s", (dish_id,))

    async def was_ever_ordered(self, dish_id: UUID) -> bool:
        row = await self._executor.fetch_one(
            "select exists (select 1 from order_items where dish_id = %s) as ordered", (dish_id,)
        )
        return row["ordered"]

    async def delete_dish(self, dish_id: UUID, restaurant_id: UUID) -> bool:
        deleted_rows = await self._executor.execute(
            "delete from dishes where id = %s and restaurant_id = %s", (dish_id, restaurant_id)
        )
        return deleted_rows == 1
