"""Load db seed data (format D6) into the database in one transaction.

Safe to re-run: reference data is matched on natural keys, and existing users are never
modified, so their preferences, orders and conversations are only created once.

Usage: python -m app.jobs.seed /data/seed.json
"""

import asyncio
import json
import logging
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from app.core.config import get_settings
from app.core.database import Database, Transaction
from app.repositories.conversation_repo import ConversationRepo
from app.repositories.dish_repo import DishRepo
from app.repositories.order_repo import OrderRepo
from app.repositories.preference_repo import PreferenceRepo
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.settings_repo import SettingsRepo
from app.repositories.user_repo import UserRepo

logger = logging.getLogger(__name__)


@dataclass
class SeedIds:
    """Natural key -> uuid, filled as each table is loaded."""

    countries: dict[str, UUID] = field(default_factory=dict)
    cuisines: dict[str, UUID] = field(default_factory=dict)
    allergens: dict[str, UUID] = field(default_factory=dict)
    ingredients: dict[str, UUID] = field(default_factory=dict)
    restaurants: dict[str, UUID] = field(default_factory=dict)
    categories: dict[tuple[str, str], UUID] = field(default_factory=dict)
    dishes: dict[tuple[str, str], UUID] = field(default_factory=dict)
    new_users: dict[str, UUID] = field(default_factory=dict)


def _money(value: float | int) -> Decimal:
    return Decimal(str(value))


def _timestamp(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


async def _load_lookups(tx: Transaction, seed: dict[str, Any], ids: SeedIds) -> None:
    restaurants = RestaurantRepo(tx)
    dishes = DishRepo(tx)
    for country in seed["countries"]:
        ids.countries[country["code"]] = await restaurants.upsert_country(
            country["code"], country["name"], country["currency"]
        )
    for cuisine in seed["cuisines"]:
        ids.cuisines[cuisine["code"]] = await restaurants.upsert_cuisine(cuisine["name"], cuisine.get("icon"))
    for allergen in seed["allergens"]:
        ids.allergens[allergen["code"]] = await dishes.upsert_allergen(
            allergen["code"], allergen["name"], allergen.get("icon")
        )
    for ingredient in seed["ingredients"]:
        ids.ingredients[ingredient["name"]] = await dishes.upsert_ingredient(ingredient["name"])
    for link in seed["ingredient_allergens"]:
        await dishes.link_ingredient_allergen(ids.ingredients[link["ingredient"]], ids.allergens[link["allergen"]])


async def _load_menus(tx: Transaction, seed: dict[str, Any], ids: SeedIds) -> None:
    restaurants = RestaurantRepo(tx)
    dishes = DishRepo(tx)
    for restaurant in seed["restaurants"]:
        country_id = ids.countries[restaurant["country_code"]]
        restaurant_id = await restaurants.find_restaurant_id(restaurant["name"], country_id)
        if restaurant_id is None:
            restaurant_id = await restaurants.insert_restaurant(
                restaurant["name"], ids.cuisines[restaurant["cuisine"]], country_id, restaurant.get("logo_url")
            )
        ids.restaurants[restaurant["code"]] = restaurant_id

    for category in seed["categories"]:
        key = (category["restaurant"], category["name"])
        ids.categories[key] = await restaurants.upsert_category(
            ids.restaurants[category["restaurant"]], category["name"], category["sort_order"]
        )

    for dish in seed["dishes"]:
        restaurant_id = ids.restaurants[dish["restaurant"]]
        dish_id = await dishes.find_dish_id(restaurant_id, dish["name"])
        if dish_id is None:
            dish_id = await dishes.insert_dish(
                restaurant_id=restaurant_id,
                category_id=ids.categories[(dish["restaurant"], dish["category"])],
                name=dish["name"],
                description=dish.get("description"),
                price=_money(dish["price"]),
                image_url=dish.get("image_url"),
                is_vegetarian=dish["is_vegetarian"],
                spice_level=dish["spice_level"],
                allows_modification=dish["allows_modification"],
                is_available=dish["is_available"],
            )
            for ingredient in dish["ingredients"]:
                await dishes.link_dish_ingredient(
                    dish_id, ids.ingredients[ingredient["name"]], ingredient["is_removable"]
                )
        ids.dishes[(dish["restaurant"], dish["name"])] = dish_id


async def _load_users(tx: Transaction, seed: dict[str, Any], ids: SeedIds) -> None:
    users = UserRepo(tx)
    for user in seed["users"]:
        user_id = await users.insert_if_absent(
            email=user["email"],
            password=user["password"],
            full_name=user["full_name"],
            role=user["role"],
            restaurant_id=ids.restaurants[user["restaurant"]] if user.get("restaurant") else None,
            gender=user.get("gender"),
            birth_date=date.fromisoformat(user["birth_date"]) if user.get("birth_date") else None,
            country_id=ids.countries[user["country_code"]] if user.get("country_code") else None,
            ai_profile=user.get("ai_profile") or "",
            ai_profile_version=user.get("ai_profile_version", 0),
            email_verified=user.get("email_verified", True),
        )
        if user_id is not None:
            ids.new_users[user["email"]] = user_id


async def _load_user_history(tx: Transaction, seed: dict[str, Any], ids: SeedIds) -> None:
    preferences = PreferenceRepo(tx)
    orders = OrderRepo(tx)
    conversations = ConversationRepo(tx)

    for preference in seed["user_preferences"]:
        user_id = ids.new_users.get(preference["user"])
        if user_id is None:
            continue
        await preferences.insert(
            user_id=user_id,
            preference_type=preference["type"],
            value=preference["value"],
            allergen_id=ids.allergens[preference["allergen"]] if preference.get("allergen") else None,
            ingredient_id=ids.ingredients[preference["ingredient"]] if preference.get("ingredient") else None,
            source=preference["source"],
            is_active=preference["is_active"],
            created_at=_timestamp(preference["created_at"]),
        )

    for order in seed["orders"]:
        user_id = ids.new_users.get(order["user"])
        if user_id is None:
            continue
        order_id = await orders.insert_order(
            user_id=user_id,
            restaurant_id=ids.restaurants[order["restaurant"]],
            status=order["status"],
            subtotal=_money(order["subtotal"]),
            total=_money(order["total"]),
            currency=order["currency"],
            notes=order.get("notes"),
            placed_at=_timestamp(order.get("placed_at")),
            created_at=_timestamp(order["created_at"]),
        )
        for item in order["items"]:
            await orders.insert_item(
                order_id=order_id,
                dish_id=ids.dishes[(item["restaurant"], item["dish_name"])],
                dish_name=item["dish_name"],
                unit_price=_money(item["unit_price"]),
                quantity=item["quantity"],
                modification_note=item.get("modification_note"),
            )

    for conversation in seed["conversations"]:
        user_id = ids.new_users.get(conversation["user"])
        if user_id is None:
            continue
        conversation_id = await conversations.insert_conversation(
            user_id=user_id,
            restaurant_id=ids.restaurants[conversation["restaurant"]] if conversation.get("restaurant") else None,
            agent=conversation.get("agent", "chat"),
            summary=conversation.get("summary"),
            extracted_preferences=conversation.get("extracted_preferences") or {},
            created_at=_timestamp(conversation["created_at"]),
        )
        for message in conversation["messages"]:
            await conversations.insert_message(
                conversation_id=conversation_id,
                role=message["role"],
                content=message["content"],
                metadata=message.get("metadata") or {},
                created_at=_timestamp(message["created_at"]),
            )


async def load_seed(database: Database, seed: dict[str, Any]) -> SeedIds:
    ids = SeedIds()
    async with database.transaction() as tx:
        await _load_lookups(tx, seed, ids)
        await _load_menus(tx, seed, ids)
        await _load_users(tx, seed, ids)
        await _load_user_history(tx, seed, ids)
    return ids


async def _load_agent_settings(database: Database, settings_path: Path) -> None:
    """Default model settings per agent; existing rows (admin edits) are never overwritten."""
    if not settings_path.is_file():
        return
    repo = SettingsRepo(database)
    for row in json.loads(settings_path.read_text(encoding="utf-8")):
        await repo.insert_default(row["agent"], row["model"], row["max_tokens"], row["summaries_count"])


async def _main(seed_path: Path) -> None:
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    database = Database(get_settings().database_url.get_secret_value())
    await database.open()
    try:
        ids = await load_seed(database, seed)
        await _load_agent_settings(database, seed_path.parent / "agent_settings.json")
    finally:
        await database.close()
    logger.info(
        "Seed loaded: %d restaurants, %d dishes, %d new users (%d users already existed and were left untouched)",
        len(ids.restaurants),
        len(ids.dishes),
        len(ids.new_users),
        len(seed["users"]) - len(ids.new_users),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m app.jobs.seed <path to seed.json>")
    asyncio.run(_main(Path(sys.argv[1])))
