from itertools import groupby
from uuid import UUID

from app.core.database import Database
from app.core.errors import AppError
from app.repositories.dish_repo import DishRepo
from app.repositories.order_repo import OrderRepo
from app.repositories.restaurant_repo import RestaurantRepo
from app.schemas.auth import SessionUser
from app.schemas.catalog import (
    Allergen,
    Country,
    Cuisine,
    DishCard,
    DishDetail,
    MenuCategory,
    RestaurantCard,
    RestaurantList,
    RestaurantMenu,
)
from app.services.allergy import AllergyProfile, load_allergy_profile


def to_dish_card(row: dict, allergy_profile: AllergyProfile) -> DishCard:
    return DishCard(**row, allergy_warnings=allergy_profile.warnings_for(row["allergen_codes"]))


async def list_countries(database: Database) -> list[Country]:
    return [Country(**row) for row in await RestaurantRepo(database).list_countries()]


async def list_allergens(database: Database) -> list[Allergen]:
    return [Allergen(**row) for row in await DishRepo(database).list_allergens()]


async def list_cuisines(database: Database, user: SessionUser) -> list[Cuisine]:
    return [Cuisine(**row) for row in await RestaurantRepo(database).list_cuisines_in_country(user.country_id)]


async def list_restaurants(database: Database, user: SessionUser, cuisine_id: UUID | None) -> RestaurantList:
    cart = await OrderRepo(database).get_cart(user.id)
    locked_restaurant_id = cart["restaurant_id"] if cart else None
    rows = await RestaurantRepo(database).list_in_country(
        user.country_id, cuisine_id=cuisine_id, only_restaurant_id=locked_restaurant_id
    )
    return RestaurantList(
        restaurants=[RestaurantCard(**row) for row in rows],
        locked_to_restaurant_id=locked_restaurant_id,
    )


async def get_menu(database: Database, user: SessionUser, restaurant_id: UUID) -> RestaurantMenu:
    restaurant = await RestaurantRepo(database).get_in_country(restaurant_id, user.country_id)
    if restaurant is None:
        raise AppError(404, "restaurant_not_found", "المطعم غير متاح في دولتك.")
    cart = await OrderRepo(database).get_cart(user.id)
    if cart and cart["restaurant_id"] != restaurant_id:
        raise AppError(409, "cart_locked", f"سلتك من {cart['restaurant_name']}. أفرغ السلة لتتصفح مطعمًا آخر.")

    allergy_profile = await load_allergy_profile(database, user)
    dish_rows = await DishRepo(database).list_menu(restaurant_id, user.country_id)
    categories = [
        MenuCategory(name=category_name, dishes=[to_dish_card(row, allergy_profile) for row in rows])
        for category_name, rows in groupby(dish_rows, key=lambda row: row["category_name"])
    ]
    restaurant_card = RestaurantCard(
        id=restaurant["id"],
        name=restaurant["name"],
        logo_url=restaurant["logo_url"],
        cuisine_id=restaurant["cuisine_id"],
        cuisine_name=restaurant["cuisine_name"],
        cuisine_icon=restaurant["cuisine_icon"],
    )
    return RestaurantMenu(restaurant=restaurant_card, categories=categories)


async def get_dish(database: Database, user: SessionUser, dish_id: UUID) -> DishDetail:
    row = await DishRepo(database).get_in_country(dish_id, user.country_id)
    if row is None:
        raise AppError(404, "dish_not_found", "الطبق غير متاح في دولتك.")
    allergy_profile = await load_allergy_profile(database, user)
    return DishDetail(**row, allergy_warnings=allergy_profile.warnings_for(row["allergen_codes"]))
