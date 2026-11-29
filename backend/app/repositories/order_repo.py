from datetime import datetime
from decimal import Decimal
from uuid import UUID

from app.core.database import Executor, Row


class OrderRepo:
    """orders and order_items. A cart is an order with status 'cart' (one per user)."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def insert_order(
        self,
        *,
        user_id: UUID,
        restaurant_id: UUID,
        status: str,
        subtotal: Decimal,
        total: Decimal,
        currency: str,
        notes: str | None,
        placed_at: datetime | None,
        created_at: datetime,
    ) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into orders (user_id, restaurant_id, status, subtotal, total, currency,
                                notes, placed_at, created_at)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            returning id
            """,
            (user_id, restaurant_id, status, subtotal, total, currency, notes, placed_at, created_at),
        )
        return row["id"]

    async def insert_item(
        self,
        *,
        order_id: UUID,
        dish_id: UUID,
        dish_name: str,
        unit_price: Decimal,
        quantity: int,
        modification_note: str | None,
    ) -> None:
        await self._executor.execute(
            """
            insert into order_items (order_id, dish_id, dish_name, unit_price, quantity, modification_note)
            values (%s, %s, %s, %s, %s, %s)
            """,
            (order_id, dish_id, dish_name, unit_price, quantity, modification_note),
        )

    async def get_cart(self, user_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            """
            select o.id, o.restaurant_id, r.name as restaurant_name, r.logo_url as restaurant_logo_url,
                   o.currency, o.notes
            from orders o join restaurants r on r.id = o.restaurant_id
            where o.user_id = %s and o.status = 'cart'
            """,
            (user_id,),
        )

    async def create_cart(self, user_id: UUID, restaurant_id: UUID, currency: str) -> UUID | None:
        """Returns None when the user already has a cart (one cart per user, partial unique index)."""
        row = await self._executor.fetch_one(
            """
            insert into orders (user_id, restaurant_id, status, currency)
            values (%s, %s, 'cart', %s)
            on conflict (user_id) where status = 'cart' do nothing
            returning id
            """,
            (user_id, restaurant_id, currency),
        )
        return row["id"] if row else None

    async def list_items(self, order_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select oi.id, oi.dish_id, oi.dish_name, oi.unit_price, oi.quantity, oi.modification_note,
                   d.image_url
            from order_items oi join dishes d on d.id = oi.dish_id
            where oi.order_id = %s
            order by oi.dish_name
            """,
            (order_id,),
        )

    async def find_item_by_dish(self, order_id: UUID, dish_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            "select id, quantity from order_items where order_id = %s and dish_id = %s",
            (order_id, dish_id),
        )

    async def set_item_quantity(self, item_id: UUID, order_id: UUID, quantity: int) -> bool:
        updated_rows = await self._executor.execute(
            "update order_items set quantity = %s where id = %s and order_id = %s",
            (quantity, item_id, order_id),
        )
        return updated_rows == 1

    async def set_item_note(self, item_id: UUID, order_id: UUID, modification_note: str | None) -> bool:
        updated_rows = await self._executor.execute(
            "update order_items set modification_note = %s where id = %s and order_id = %s",
            (modification_note, item_id, order_id),
        )
        return updated_rows == 1

    async def delete_item(self, item_id: UUID, order_id: UUID) -> bool:
        deleted_rows = await self._executor.execute(
            "delete from order_items where id = %s and order_id = %s",
            (item_id, order_id),
        )
        return deleted_rows == 1

    async def count_items(self, order_id: UUID) -> int:
        row = await self._executor.fetch_one(
            "select count(*) as item_count from order_items where order_id = %s", (order_id,)
        )
        return row["item_count"]

    async def delete_cart(self, order_id: UUID, user_id: UUID) -> None:
        await self._executor.execute(
            "delete from orders where id = %s and user_id = %s and status = 'cart'",
            (order_id, user_id),
        )

    async def set_notes(self, order_id: UUID, user_id: UUID, notes: str | None) -> None:
        await self._executor.execute(
            "update orders set notes = %s where id = %s and user_id = %s and status = 'cart'",
            (notes, order_id, user_id),
        )

    async def refresh_item_snapshots(self, order_id: UUID) -> int:
        """Copies the current dish name and price into the cart items; returns unavailable item count."""
        await self._executor.execute(
            """
            update order_items oi set dish_name = d.name, unit_price = d.price
            from dishes d where d.id = oi.dish_id and oi.order_id = %s
            """,
            (order_id,),
        )
        row = await self._executor.fetch_one(
            """
            select count(*) as unavailable from order_items oi join dishes d on d.id = oi.dish_id
            where oi.order_id = %s and not d.is_available
            """,
            (order_id,),
        )
        return row["unavailable"]

    async def place_cart(self, order_id: UUID, user_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            """
            update orders o set status = 'placed', placed_at = now(),
                   subtotal = totals.amount, total = totals.amount
            from (select coalesce(sum(unit_price * quantity), 0) as amount
                  from order_items where order_id = %(order_id)s) totals
            where o.id = %(order_id)s and o.user_id = %(user_id)s and o.status = 'cart'
            returning o.id, o.total, o.currency, o.placed_at
            """,
            {"order_id": order_id, "user_id": user_id},
        )

    async def list_past_orders(self, user_id: UUID) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select o.id, o.status, o.total, o.currency, o.notes, o.placed_at, r.name as restaurant_name,
                   r.logo_url as restaurant_logo_url,
                   (select json_agg(json_build_object('dish_name', oi.dish_name, 'quantity', oi.quantity,
                                                      'unit_price', oi.unit_price,
                                                      'modification_note', oi.modification_note)
                                    order by oi.dish_name)
                    from order_items oi where oi.order_id = o.id) as items
            from orders o join restaurants r on r.id = o.restaurant_id
            where o.user_id = %s and o.status <> 'cart'
            order by o.placed_at desc nulls last
            limit 50
            """,
            (user_id,),
        )

    async def list_recent_restaurant_ids(self, user_id: UUID) -> list[UUID]:
        rows = await self._executor.fetch_all(
            """
            select restaurant_id from orders where user_id = %s and status <> 'cart'
            group by restaurant_id order by max(placed_at) desc nulls last limit 5
            """,
            (user_id,),
        )
        return [row["restaurant_id"] for row in rows]

    async def top_dishes_for_restaurant(self, restaurant_id: UUID, limit: int, days: int | None = None) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select oi.dish_id, d.name as dish_name, sum(oi.quantity) as quantity_ordered,
                   count(distinct o.id) as orders, sum(oi.quantity * oi.unit_price) as revenue
            from order_items oi
            join orders o on o.id = oi.order_id
            join dishes d on d.id = oi.dish_id
            where o.restaurant_id = %s and o.status <> 'cart'
              and (%s::int is null or o.placed_at >= now() - make_interval(days => %s::int))
            group by oi.dish_id, d.name
            order by quantity_ordered desc
            limit %s
            """,
            (restaurant_id, days, days, limit),
        )
