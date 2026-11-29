from uuid import UUID

from app.core.database import Database
from app.core.errors import AppError
from app.repositories.dish_repo import DishRepo
from app.repositories.restaurant_repo import RestaurantRepo
from app.schemas.auth import SessionUser
from app.schemas.owner import KnownIngredient, NewDishRequest, OwnerDishDetail, OwnerRestaurant
from app.services.allergy import AllergyProfile
from app.services.catalog_service import to_dish_card

NO_ALLERGIES = AllergyProfile({})


async def get_restaurant(database: Database, user: SessionUser) -> OwnerRestaurant:
    """The owner's restaurant only: the id comes from the session."""
    restaurant = await RestaurantRepo(database).get_by_id(user.restaurant_id)
    if restaurant is None:
        raise AppError(404, "restaurant_not_found", "المطعم غير موجود.")
    categories = await RestaurantRepo(database).list_categories(user.restaurant_id)
    dishes = await DishRepo(database).list_for_restaurant(user.restaurant_id)
    return OwnerRestaurant(
        id=str(restaurant["id"]),
        name=restaurant["name"],
        logo_url=restaurant["logo_url"],
        cuisine_name=restaurant["cuisine_name"],
        country_code=restaurant["country_code"],
        currency=restaurant["currency"],
        categories=[row["name"] for row in categories],
        dishes=[to_dish_card(row, NO_ALLERGIES) for row in dishes],
    )


async def add_dish(database: Database, user: SessionUser, request: NewDishRequest) -> OwnerRestaurant:
    async with database.transaction() as tx:
        dishes = DishRepo(tx)
        if await dishes.find_dish_id(user.restaurant_id, request.name.strip()):
            raise AppError(409, "dish_exists", "يوجد طبق بنفس الاسم في مطعمك.")
        restaurants = RestaurantRepo(tx)
        existing_categories = await restaurants.list_categories(user.restaurant_id)
        category_id = await restaurants.upsert_category(
            user.restaurant_id,
            request.category_name.strip(),
            next((row["sort_order"] for row in existing_categories if row["name"] == request.category_name.strip()),
                 len(existing_categories) + 1),
        )
        dish_id = await dishes.insert_dish(
            restaurant_id=user.restaurant_id,
            category_id=category_id,
            name=request.name.strip(),
            description=(request.description or "").strip() or None,
            price=request.price,
            image_url=str(request.image_url) if request.image_url else None,
            is_vegetarian=request.is_vegetarian,
            spice_level=request.spice_level,
            allows_modification=request.allows_modification,
            is_available=True,
        )
        await _link_ingredients(dishes, dish_id, request)
    return await get_restaurant(database, user)


async def _link_ingredients(dishes: DishRepo, dish_id: UUID, request: NewDishRequest) -> None:
    allergen_ids = {row["code"]: row["id"] for row in await dishes.list_allergens()}
    for ingredient in request.ingredients:
        if set(ingredient.allergen_codes) - set(allergen_ids):
            raise AppError(422, "unknown_allergen", "نوع حساسية غير معروف.")
        ingredient_id = await dishes.upsert_ingredient(ingredient.name.strip())
        await dishes.link_dish_ingredient(dish_id, ingredient_id, ingredient.is_removable)
        for allergen_code in ingredient.allergen_codes:
            await dishes.link_ingredient_allergen(ingredient_id, allergen_ids[allergen_code])


async def _own_dish(database: Database, user: SessionUser, dish_id: UUID) -> dict:
    restaurant = await RestaurantRepo(database).get_by_id(user.restaurant_id)
    dish = await DishRepo(database).get_in_country(dish_id, restaurant["country_id"])
    if dish is None or dish["restaurant_id"] != user.restaurant_id:
        raise AppError(404, "dish_not_found", "الطبق غير موجود في مطعمك.")
    return dish


async def get_dish(database: Database, user: SessionUser, dish_id: UUID) -> OwnerDishDetail:
    dish = await _own_dish(database, user, dish_id)
    known = {row["name"]: row["allergen_codes"] for row in await DishRepo(database).list_ingredients_with_allergens()}
    return OwnerDishDetail(
        id=str(dish["id"]),
        name=dish["name"],
        description=dish["description"],
        category_name=dish["category_name"],
        price=dish["price"],
        image_url=dish["image_url"],
        is_vegetarian=dish["is_vegetarian"],
        spice_level=dish["spice_level"],
        allows_modification=dish["allows_modification"],
        is_available=dish["is_available"],
        ingredients=[
            {"name": item["name"], "is_removable": item["is_removable"], "allergen_codes": known.get(item["name"], [])}
            for item in dish["ingredients"]
        ],
    )


async def update_dish(database: Database, user: SessionUser, dish_id: UUID, request: NewDishRequest) -> OwnerRestaurant:
    await _own_dish(database, user, dish_id)
    async with database.transaction() as tx:
        dishes = DishRepo(tx)
        existing_id = await dishes.find_dish_id(user.restaurant_id, request.name.strip())
        if existing_id and existing_id != dish_id:
            raise AppError(409, "dish_exists", "يوجد طبق آخر بنفس الاسم في مطعمك.")
        restaurants = RestaurantRepo(tx)
        categories = await restaurants.list_categories(user.restaurant_id)
        category_id = await restaurants.upsert_category(
            user.restaurant_id,
            request.category_name.strip(),
            next((row["sort_order"] for row in categories if row["name"] == request.category_name.strip()), len(categories) + 1),
        )
        await dishes.update_dish(
            dish_id=dish_id,
            restaurant_id=user.restaurant_id,
            category_id=category_id,
            name=request.name.strip(),
            description=(request.description or "").strip() or None,
            price=request.price,
            image_url=str(request.image_url) if request.image_url else None,
            is_vegetarian=request.is_vegetarian,
            spice_level=request.spice_level,
            allows_modification=request.allows_modification,
        )
        # Past orders keep their own name and price snapshots, so editing is safe for history.
        await dishes.clear_dish_ingredients(dish_id)
        await _link_ingredients(dishes, dish_id, request)
    return await get_restaurant(database, user)


async def delete_dish(database: Database, user: SessionUser, dish_id: UUID) -> OwnerRestaurant:
    await _own_dish(database, user, dish_id)
    dishes = DishRepo(database)
    if await dishes.was_ever_ordered(dish_id):
        raise AppError(409, "dish_has_orders", "هذا الطبق موجود في طلبات سابقة، لذلك لا يُحذف حفاظًا على السجل. أخفه بدلًا من ذلك.")
    await dishes.delete_dish(dish_id, user.restaurant_id)
    return await get_restaurant(database, user)


async def set_availability(database: Database, user: SessionUser, dish_id: UUID, is_available: bool) -> OwnerRestaurant:
    if not await DishRepo(database).set_availability(dish_id, user.restaurant_id, is_available):
        raise AppError(404, "dish_not_found", "الطبق غير موجود في مطعمك.")
    return await get_restaurant(database, user)


async def list_ingredients(database: Database) -> list[KnownIngredient]:
    return [KnownIngredient(**row) for row in await DishRepo(database).list_ingredients_with_allergens()]
