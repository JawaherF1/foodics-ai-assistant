"""Explore screen per customer (decision D2), cached and refreshed after each conversation or order."""

import json
import logging
import time
from dataclasses import dataclass
from uuid import UUID

from app.agents import trend_agent
from app.core.database import Database
from app.core.errors import AppError
from app.core.llm import LLMClient, LLMUnavailable
from app.repositories.dish_repo import DishRepo
from app.repositories.order_repo import OrderRepo
from app.repositories.preference_repo import PreferenceRepo
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.trend_repo import TrendRepo
from app.repositories.user_repo import UserRepo
from app.schemas.auth import SessionUser
from app.schemas.catalog import DishCard, ExplorePage
from app.services import preference_service
from app.services.allergy import load_allergy_profile
from app.services.catalog_service import to_dish_card

logger = logging.getLogger(__name__)

CANDIDATE_COUNT = 30
# The Explore feed scrolls: the AI ranks the first candidates, the rest follow in rule-based order.
FEED_POOL_SIZE = 150
CACHE_SECONDS = 6 * 3600
REJECTED_PREFIX = "اقتراح مرفوض: "


@dataclass
class _CachedExplore:
    dishes: list[DishCard]
    created_at: float


# In-process cache: refreshed after each conversation or order, and expires after a few hours.
_cache: dict[UUID, _CachedExplore] = {}


def invalidate(user_id: UUID) -> None:
    _cache.pop(user_id, None)


def _fallback_reason(row: dict, country_name: str | None) -> str:
    if row["from_usual_restaurant"]:
        return f"من مطعم طلبت منه سابقًا: {row['restaurant_name']}"
    if row["times_ordered"]:
        return f"من الأكثر طلبًا في {country_name or 'دولتك'}"
    return "جديد عليك، جرّبه"


async def get_explore_page(database: Database, llm: LLMClient, user: SessionUser, offset: int, limit: int) -> ExplorePage:
    cached = _cache.get(user.id)
    if cached is None or time.monotonic() - cached.created_at >= CACHE_SECONDS:
        await _build_feed(database, llm, user)
        cached = _cache[user.id]
    return ExplorePage(dishes=cached.dishes[offset:offset + limit], has_more=offset + limit < len(cached.dishes))


async def _build_feed(database: Database, llm: LLMClient, user: SessionUser) -> None:

    preferences = await PreferenceRepo(database).list_active(user.id)
    rejected_names = [row["value"].removeprefix(REJECTED_PREFIX) for row in preferences
                      if row["type"] == "dislike" and row["value"].startswith(REJECTED_PREFIX)]
    recent_restaurant_ids = await OrderRepo(database).list_recent_restaurant_ids(user.id)
    candidates = await DishRepo(database).explore_candidates(
        country_id=user.country_id,
        exclude_allergen_ids=await PreferenceRepo(database).list_active_allergen_ids(user.id),
        exclude_dish_names=rejected_names,
        preferred_restaurant_ids=recent_restaurant_ids,
        limit=FEED_POOL_SIZE,
    )
    rows_by_id = {row["id"]: row for row in candidates}
    allergy_profile = await load_allergy_profile(database, user)

    try:
        profile = await UserRepo(database).get_ai_profile(user.id)
        trends = await TrendRepo(database).list_latest_for_country(user.country_id, 10)
        restaurants = RestaurantRepo(database)
        recent_restaurant_names = [
            restaurant["name"]
            for restaurant_id in recent_restaurant_ids
            if (restaurant := await restaurants.get_in_country(restaurant_id, user.country_id))
        ]
        picks = await trend_agent.rank_explore(
            database=database,
            llm=llm,
            candidates=candidates[:CANDIDATE_COUNT],
            customer_report=profile["ai_profile"] if profile else "",
            preferences=[{"type": row["type"], "value": row["value"]} for row in preferences],
            recent_restaurants=recent_restaurant_names,
            trends=[{"food_topic": row["food_topic"], "growth": row["growth"]} for row in trends],
        )
        dishes = [
            to_dish_card(rows_by_id[pick.dish_id], allergy_profile).model_copy(update={"reason": pick.reason})
            for pick in picks
        ]
    except (LLMUnavailable, json.JSONDecodeError):
        logger.info("Explore ranking model unavailable; using the rule-based order")
        dishes = []

    ranked_ids = {dish.id for dish in dishes}
    dishes += [
        to_dish_card(row, allergy_profile).model_copy(update={"reason": _fallback_reason(row, user.country_name)})
        for row in candidates
        if row["id"] not in ranked_ids
    ]
    _cache[user.id] = _CachedExplore(dishes=dishes, created_at=time.monotonic())


async def reject_suggestion(database: Database, user: SessionUser, dish_id: UUID) -> None:
    """A rejected suggestion is saved as a dislike, so it is never suggested again."""
    dish = await DishRepo(database).get_in_country(dish_id, user.country_id)
    if dish is None:
        raise AppError(404, "dish_not_found", "الطبق غير متاح في دولتك.")
    await preference_service.save_preference(database, user.id, "dislike", REJECTED_PREFIX + dish["name"])
    cached = _cache.get(user.id)
    if cached:
        cached.dishes = [card for card in cached.dishes if card.id != dish_id]
