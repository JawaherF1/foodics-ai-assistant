from decimal import Decimal
from uuid import UUID

from app.core.database import Database, Executor
from app.core.errors import AppError
from app.repositories.dish_repo import DishRepo
from app.repositories.order_repo import OrderRepo
from app.repositories.preference_repo import PreferenceRepo
from app.schemas.auth import SessionUser
from app.schemas.cart import Cart, CartItem, PastOrder, PlacedOrder
from app.services.allergy import load_allergy_profile


async def _automatic_modification_note(executor: Executor, user: SessionUser, dish_id: UUID) -> str | None:
    """'بدون X' when every ingredient carrying the customer's allergens can be removed."""
    allergen_ids = await PreferenceRepo(executor).list_active_allergen_ids(user.id)
    if not allergen_ids:
        return None
    ingredients = await DishRepo(executor).list_removable_allergen_ingredients(dish_id, allergen_ids)
    if not ingredients or not all(row["is_removable"] for row in ingredients):
        return None
    return "بدون " + "، ".join(row["ingredient_name"] for row in ingredients)


async def get_cart(executor: Executor, user: SessionUser) -> Cart:
    orders = OrderRepo(executor)
    cart = await orders.get_cart(user.id)
    if cart is None:
        return Cart(
            id=None, restaurant_id=None, restaurant_name=None, restaurant_logo_url=None,
            currency=None, notes=None, items=[], subtotal=Decimal("0"),
        )
    item_rows = await orders.list_items(cart["id"])
    allergy_profile = await load_allergy_profile(executor, user)
    dish_rows = await DishRepo(executor).get_many_in_country([row["dish_id"] for row in item_rows], user.country_id)
    allergen_codes_by_dish = {row["id"]: row["allergen_codes"] for row in dish_rows}
    items = [
        CartItem(**row, allergy_warnings=allergy_profile.warnings_for(allergen_codes_by_dish.get(row["dish_id"], [])))
        for row in item_rows
    ]
    return Cart(
        id=cart["id"],
        restaurant_id=cart["restaurant_id"],
        restaurant_name=cart["restaurant_name"],
        restaurant_logo_url=cart["restaurant_logo_url"],
        currency=cart["currency"],
        notes=cart["notes"],
        items=items,
        subtotal=sum((item.unit_price * item.quantity for item in items), Decimal("0")),
    )


MAX_QUANTITY = 50


async def add_item(
    database: Database, user: SessionUser, dish_id: UUID, quantity: int, modification_note: str | None = None
) -> Cart:
    # Enforced here, not only in the HTTP schema: the chat tool calls this service directly.
    quantity = max(1, min(int(quantity), MAX_QUANTITY))
    async with database.transaction() as tx:
        dish = await DishRepo(tx).get_in_country(dish_id, user.country_id)
        if dish is None:
            raise AppError(404, "dish_not_found", "الطبق غير متاح في دولتك.")
        if not dish["is_available"]:
            raise AppError(409, "dish_unavailable", "هذا الطبق غير متوفر حاليًا.")

        orders = OrderRepo(tx)
        cart = await orders.get_cart(user.id)
        if cart is None:
            # create_cart returns None when another request created the cart at the same moment.
            await orders.create_cart(user.id, dish["restaurant_id"], dish["currency"])
            cart = await orders.get_cart(user.id)
        if cart["restaurant_id"] != dish["restaurant_id"]:
            raise AppError(
                409,
                "cart_restaurant_conflict",
                f"سلتك من {cart['restaurant_name']}. أفرغ السلة أولًا لتطلب من {dish['restaurant_name']}.",
            )
        cart_id = cart["id"]

        existing_item = await orders.find_item_by_dish(cart_id, dish_id)
        if existing_item:
            await orders.set_item_quantity(existing_item["id"], cart_id, min(existing_item["quantity"] + quantity, MAX_QUANTITY))
            if modification_note:
                await orders.set_item_note(existing_item["id"], cart_id, modification_note)
        else:
            await orders.insert_item(
                order_id=cart_id,
                dish_id=dish_id,
                dish_name=dish["name"],
                unit_price=dish["price"],
                quantity=quantity,
                modification_note=modification_note or await _automatic_modification_note(tx, user, dish_id),
            )
        return await get_cart(tx, user)


async def _require_cart_id(executor: Executor, user: SessionUser) -> UUID:
    cart = await OrderRepo(executor).get_cart(user.id)
    if cart is None:
        raise AppError(404, "cart_empty", "السلة فارغة.")
    return cart["id"]


async def update_item(
    database: Database, user: SessionUser, item_id: UUID, quantity: int | None, modification_note: str | None
) -> Cart:
    async with database.transaction() as tx:
        cart_id = await _require_cart_id(tx, user)
        orders = OrderRepo(tx)
        found = True
        if quantity is not None:
            found = await orders.set_item_quantity(item_id, cart_id, quantity)
        if found and modification_note is not None:
            found = await orders.set_item_note(item_id, cart_id, modification_note.strip() or None)
        if not found:
            raise AppError(404, "cart_item_not_found", "العنصر غير موجود في السلة.")
        return await get_cart(tx, user)


async def remove_item(database: Database, user: SessionUser, item_id: UUID) -> Cart:
    async with database.transaction() as tx:
        cart_id = await _require_cart_id(tx, user)
        orders = OrderRepo(tx)
        if not await orders.delete_item(item_id, cart_id):
            raise AppError(404, "cart_item_not_found", "العنصر غير موجود في السلة.")
        if await orders.count_items(cart_id) == 0:
            await orders.delete_cart(cart_id, user.id)
        return await get_cart(tx, user)


async def clear_cart(database: Database, user: SessionUser) -> Cart:
    async with database.transaction() as tx:
        cart = await OrderRepo(tx).get_cart(user.id)
        if cart:
            await OrderRepo(tx).delete_cart(cart["id"], user.id)
        return await get_cart(tx, user)


async def set_notes(database: Database, user: SessionUser, notes: str | None) -> Cart:
    async with database.transaction() as tx:
        cart_id = await _require_cart_id(tx, user)
        await OrderRepo(tx).set_notes(cart_id, user.id, (notes or "").strip() or None)
        return await get_cart(tx, user)


async def checkout(database: Database, user: SessionUser) -> PlacedOrder:
    """Cart -> order in one transaction, with fresh name and price snapshots."""
    async with database.transaction() as tx:
        orders = OrderRepo(tx)
        cart_id = await _require_cart_id(tx, user)
        if await orders.count_items(cart_id) == 0:
            raise AppError(409, "cart_empty", "السلة فارغة.")
        if await orders.refresh_item_snapshots(cart_id) > 0:
            raise AppError(409, "dish_unavailable", "بعض الأطباق في سلتك لم تعد متوفرة. احذفها ثم أكمل الطلب.")
        placed = await orders.place_cart(cart_id, user.id)
        if placed is None:
            raise AppError(409, "cart_changed", "تغيّرت السلة. حاول مرة أخرى.")
        return PlacedOrder(**placed)


async def list_past_orders(database: Database, user: SessionUser) -> list[PastOrder]:
    return [PastOrder(**row) for row in await OrderRepo(database).list_past_orders(user.id)]
