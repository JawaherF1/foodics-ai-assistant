"""Chat-agent tools. Tools call services and repositories, never SQL. The user, country and restaurant
always come from the session, never from the model's arguments."""

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from app.core.agent_loop import Tool
from app.core.database import Database
from app.core.errors import AppError
from app.repositories.dish_repo import DishRepo
from app.repositories.order_repo import OrderRepo
from app.repositories.preference_repo import PreferenceRepo
from app.repositories.trend_repo import TrendRepo
from app.schemas.auth import SessionUser
from app.services import cart_service, preference_service
from app.services.allergy import AllergyProfile

MAX_SEARCH_RESULTS = 20
TREND_LIMIT = 10


@dataclass
class TurnState:
    """What the tools touched during one chat turn; used for safety checks and to update the page."""

    dishes: dict[UUID, dict[str, Any]] = field(default_factory=dict)
    cart_changed: bool = False
    preferences_changed: bool = False


def _parse_uuid(value: Any) -> UUID | None:
    try:
        return UUID(str(value)) if value else None
    except ValueError:
        raise AppError(422, "invalid_id", "معرّف غير صالح.") from None


def _parse_money(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise AppError(422, "invalid_price", "سعر غير صالح.") from None


def _dish_for_model(row: dict[str, Any], allergy_profile: AllergyProfile, allergen_names: dict[str, str]) -> dict[str, Any]:
    return {
        "dish_id": str(row["id"]),
        "name": row["name"],
        "description": (row["description"] or "")[:200],
        "price": str(row["price"]),
        "currency": row["currency"],
        "restaurant_id": str(row["restaurant_id"]),
        "restaurant_name": row["restaurant_name"],
        "category": row["category_name"],
        "is_vegetarian": row["is_vegetarian"],
        "spice_level": row["spice_level"],
        "is_available": row["is_available"],
        "allergens": [allergen_names.get(code, code) for code in row["allergen_codes"]],
        "contains_customer_allergens": allergy_profile.warnings_for(row["allergen_codes"]),
    }


def _ingredients_text(ingredients: list[dict[str, Any]], allows_modification: bool) -> str:
    """Readable for the model and safe to quote: e.g. "خبز، مخلل (يمكن طلبه بدونه)"."""
    if not allows_modification:
        return "، ".join(item["name"] for item in ingredients) + " (هذا الطبق لا يقبل إزالة أي مكوّن)"
    return "، ".join(
        f"{item['name']} (يمكن طلبه بدونه)" if item["is_removable"] else item["name"] for item in ingredients
    )


def _search_tool(
    database: Database, country_id: UUID, allergy_profile: AllergyProfile, state: TurnState,
    forced_restaurant_id: UUID | None, include_ingredients: bool = False,
) -> Tool:
    async def handler(arguments: dict[str, Any]) -> Any:
        exclude_codes = [str(code) for code in arguments.get("exclude_allergens") or []]
        allergen_rows = await DishRepo(database).list_allergens()
        allergens = {row["code"]: row["id"] for row in allergen_rows}
        allergen_names = {row["code"]: row["name"] for row in allergen_rows}
        rows = await DishRepo(database).search(
            country_id=country_id,
            restaurant_id=forced_restaurant_id or _parse_uuid(arguments.get("restaurant_id")),
            text_query=(arguments.get("query") or "").strip() or None,
            category_query=(arguments.get("category") or "").strip() or None,
            is_vegetarian=arguments.get("vegetarian"),
            min_spice_level=arguments.get("min_spice"),
            max_spice_level=arguments.get("max_spice"),
            max_price=_parse_money(arguments.get("max_price")),
            exclude_allergen_ids=[allergens[code] for code in exclude_codes if code in allergens],
            limit=min(int(arguments.get("limit") or 10), MAX_SEARCH_RESULTS),
        )
        dishes = []
        for row in rows:
            state.dishes[row["id"]] = row
            dish = _dish_for_model(row, allergy_profile, allergen_names)
            if include_ingredients:
                detail = await DishRepo(database).get_in_country(row["id"], country_id)
                dish["ingredients"] = _ingredients_text(detail["ingredients"], row["allows_modification"]) if detail else ""
            dishes.append(dish)
        return {"dishes": dishes, "count": len(rows)}

    properties: dict[str, Any] = {
        "query": {"type": "string", "description": "Arabic words to match in dish name, description, category or restaurant. The menu is written in Arabic: translate English requests (coffee -> قهوة, burger -> برجر) before searching."},
        "category": {"type": "string", "description": "Menu category name"},
        "vegetarian": {"type": "boolean"},
        "max_spice": {"type": "integer", "minimum": 0, "maximum": 3},
        "min_spice": {"type": "integer", "minimum": 0, "maximum": 3, "description": "For spicy requests"},
        "max_price": {"type": "number", "description": "Maximum price in the customer's currency"},
        "exclude_allergens": {"type": "array", "items": {"type": "string"},
                              "description": "Allergen codes to exclude: peanuts, tree_nuts, gluten, dairy, eggs, shellfish, fish, soy, sesame"},
        "limit": {"type": "integer", "minimum": 1, "maximum": MAX_SEARCH_RESULTS},
    }
    if forced_restaurant_id is None:
        properties["restaurant_id"] = {
            "type": "string",
            "description": "Limit to one restaurant. Omit to search all restaurants in the customer's country.",
        }
    return Tool(
        name="search_dishes",
        description="Search available dishes. Returns only dishes that exist, with prices and allergens.",
        parameters={"type": "object", "properties": properties},
        handler=handler,
    )


def _get_dish_tool(database: Database, country_id: UUID, allergy_profile: AllergyProfile, state: TurnState) -> Tool:
    async def handler(arguments: dict[str, Any]) -> Any:
        dish_id = _parse_uuid(arguments.get("dish_id"))
        row = await DishRepo(database).get_in_country(dish_id, country_id) if dish_id else None
        if row is None:
            return {"error": "dish not found"}
        state.dishes[row["id"]] = row
        allergen_names = {allergen["code"]: allergen["name"] for allergen in await DishRepo(database).list_allergens()}
        return {**_dish_for_model(row, allergy_profile, allergen_names), "ingredients": _ingredients_text(row["ingredients"], row["allows_modification"])}

    return Tool(
        name="get_dish",
        description="Full details of one dish, including ingredients and which can be removed.",
        parameters={"type": "object", "properties": {"dish_id": {"type": "string"}}, "required": ["dish_id"]},
        handler=handler,
    )


def _get_trends_tool(database: Database, country_id: UUID) -> Tool:
    async def handler(_: dict[str, Any]) -> Any:
        rows = await TrendRepo(database).list_latest_for_country(country_id, TREND_LIMIT)
        return {
            "trends": [
                {"food_topic": row["food_topic"], "hashtag": row["hashtag"], "views": row["views"], "growth": row["growth"]}
                for row in rows
            ]
        }

    return Tool(
        name="get_trends",
        description="Current food trends on TikTok in this country, with growth since the previous fetch.",
        parameters={"type": "object", "properties": {}},
        handler=handler,
    )


def customer_tools(
    database: Database, user: SessionUser, allergy_profile: AllergyProfile, state: TurnState, allergen_codes: list[str]
) -> list[Tool]:
    async def add_allergy(arguments: dict[str, Any]) -> Any:
        name = await preference_service.add_allergy(database, user.id, str(arguments.get("allergen_code")), source="chat")
        state.preferences_changed = True
        return {"saved": True, "allergy": name}

    async def save_preference(arguments: dict[str, Any]) -> Any:
        value = str(arguments.get("value") or "").strip()
        if not value:
            return {"error": "value is required"}
        await preference_service.save_preference(database, user.id, arguments.get("type"), value)
        state.preferences_changed = True
        return {"saved": True}

    async def add_to_cart(arguments: dict[str, Any]) -> Any:
        dish_id = _parse_uuid(arguments.get("dish_id"))
        note = str(arguments.get("modification_note") or "").strip()[:300] or None
        cart = await cart_service.add_item(database, user, dish_id, int(arguments.get("quantity") or 1), modification_note=note)
        state.cart_changed = True
        return {
            "added": True,
            "cart_restaurant": cart.restaurant_name,
            "items": [{"name": item.dish_name, "quantity": item.quantity, "note": item.modification_note} for item in cart.items],
            "subtotal": str(cart.subtotal),
            "currency": cart.currency,
        }

    return [
        _search_tool(database, user.country_id, allergy_profile, state, forced_restaurant_id=None),
        _get_dish_tool(database, user.country_id, allergy_profile, state),
        _get_trends_tool(database, user.country_id),
        Tool(
            name="add_allergy",
            description="Save an allergy the customer mentioned.",
            parameters={
                "type": "object",
                "properties": {"allergen_code": {"type": "string", "enum": allergen_codes}},
                "required": ["allergen_code"],
            },
            handler=add_allergy,
        ),
        Tool(
            name="save_preference",
            description="Save a like, dislike, diet or budget. Replaces the previous value of the same thing.",
            parameters={
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": ["like", "dislike", "diet", "budget"]},
                    "value": {"type": "string"},
                },
                "required": ["type", "value"],
            },
            handler=save_preference,
        ),
        Tool(
            name="add_to_cart",
            description="Add a dish to the cart. Only when the customer explicitly asks to add it.",
            parameters={
                "type": "object",
                "properties": {
                    "dish_id": {"type": "string"},
                    "quantity": {"type": "integer", "minimum": 1, "maximum": 20},
                    "modification_note": {"type": "string", "description": "e.g. a removable ingredient to leave out"},
                },
                "required": ["dish_id"],
            },
            handler=add_to_cart,
        ),
    ]


def owner_tools(
    database: Database, restaurant_id: UUID, country_id: UUID, state: TurnState
) -> list[Tool]:
    no_allergies = AllergyProfile({})

    async def get_top_dishes(arguments: dict[str, Any]) -> Any:
        days = int(arguments["days"]) if arguments.get("days") else None
        rows = await OrderRepo(database).top_dishes_for_restaurant(restaurant_id, 10, days)
        return {
            "top_dishes": [
                {"dish_name": row["dish_name"], "quantity_ordered": row["quantity_ordered"], "orders": row["orders"],
                 "revenue": str(row["revenue"])}
                for row in rows
            ]
        }

    async def get_customer_preferences(_: dict[str, Any]) -> Any:
        rows = await PreferenceRepo(database).aggregate_for_restaurant_customers(restaurant_id)
        return {"preferences": [{"type": row["type"], "value": row["value"], "customers": row["customers"]} for row in rows]}

    async def get_own_dish(arguments: dict[str, Any]) -> Any:
        dish_id = _parse_uuid(arguments.get("dish_id"))
        row = await DishRepo(database).get_in_country(dish_id, country_id) if dish_id else None
        if row is None or row["restaurant_id"] != restaurant_id:
            return {"error": "dish not found in this restaurant"}
        allergen_names = {allergen["code"]: allergen["name"] for allergen in await DishRepo(database).list_allergens()}
        return {
            **_dish_for_model(row, no_allergies, allergen_names),
            "ingredients": _ingredients_text(row["ingredients"], row["allows_modification"]),
        }

    return [
        _search_tool(database, country_id, no_allergies, state, forced_restaurant_id=restaurant_id, include_ingredients=True),
        _get_trends_tool(database, country_id),
        Tool(
            name="get_dish",
            description="One of this restaurant's dishes with its ingredients and which ones customers can ask to remove.",
            parameters={"type": "object", "properties": {"dish_id": {"type": "string"}}, "required": ["dish_id"]},
            handler=get_own_dish,
        ),
        Tool(
            name="get_top_dishes",
            description="This restaurant's most-ordered dishes (aggregated).",
            parameters={"type": "object", "properties": {"days": {"type": "integer", "minimum": 1, "maximum": 365,
                                                                  "description": "Only orders from the last N days"}}},
            handler=get_top_dishes,
        ),
        Tool(
            name="get_customer_preferences",
            description="Aggregated preferences and allergies of customers who ordered from this restaurant. No personal data.",
            parameters={"type": "object", "properties": {}},
            handler=get_customer_preferences,
        ),
    ]
