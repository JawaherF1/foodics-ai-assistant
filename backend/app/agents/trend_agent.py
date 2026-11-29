"""Trend agent: never talks to users. Fetches TikTok trends and ranks the Explore screen (decision D2)."""

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from app.core.agent_settings import load_agent_settings
from app.core.database import Database, Row
from app.core.gateway import GatewayClient, GatewayError
from app.core.llm import LLMClient, LLMUnavailable
from app.core.tracing import Trace
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.trend_repo import TrendRepo

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
TREND_ACTOR_ID = "data_xplorer~tiktok-trends"
# The actor covers hashtags for these countries only; Kuwait is not supported (reported in the README).
ACTOR_SUPPORTED_COUNTRIES = ("SA", "EG", "AE")
# Sized to stay inside the Apify free plan ($5/month): 3 countries x 20 results per day.
HASHTAGS_PER_COUNTRY = 20
# TikTok Creative Center industry id for "Food & Beverage" (checked against the actor's output).
FOOD_AND_BEVERAGE_INDUSTRY_ID = "27000000000"
MAX_EXPLORE_PICKS = 12
NOT_A_TOPIC = {"", "null", "none", "n/a"}


@dataclass(frozen=True)
class ExplorePick:
    dish_id: UUID
    reason: str


def _hashtag_label(item: dict[str, Any]) -> str:
    return str(item.get("Hashtag") or item.get("hashtag") or "").strip()


async def _map_food_topics(database: Database, llm: LLMClient, hashtags: list[dict[str, Any]], trace: Trace) -> dict[str, str | None]:
    settings = await load_agent_settings(database, "trend")
    messages = [
        {"role": "system", "content": (PROMPTS_DIR / "trend_mapping.md").read_text(encoding="utf-8")},
        {"role": "user", "content": json.dumps(hashtags, ensure_ascii=False)},
    ]
    message = await llm.complete(settings, messages, trace, json_output=True)
    topics = json.loads(message.content or "{}").get("topics", {})
    cleaned = {str(tag): str(topic).strip() if topic else "" for tag, topic in topics.items()}
    return {tag: (topic if topic.lower() not in NOT_A_TOPIC else None) for tag, topic in cleaned.items()}


async def fetch_trends(database: Database, gateway: GatewayClient, llm: LLMClient) -> dict[str, int]:
    """One new trends row per hashtag per fetch, so growth = latest views - previous fetch."""
    countries = {row["code"]: row["id"] for row in await RestaurantRepo(database).list_countries()}
    fetched_at = datetime.now(timezone.utc)
    inserted: dict[str, int] = {}
    for country_code in ACTOR_SUPPORTED_COUNTRIES:
        try:
            items = await gateway.run_apify_actor(
                TREND_ACTOR_ID,
                {"trendType": "hashtags", "countryCode": country_code, "maxItems": HASHTAGS_PER_COUNTRY, "hashtagPeriod": "7",
                 "industryId": FOOD_AND_BEVERAGE_INDUSTRY_ID},
            )
        except GatewayError:
            logger.warning("Trend fetch failed for %s", country_code)
            continue
        hashtags = [
            {"hashtag": _hashtag_label(item), "views": int(item.get("Video Views") or 0), "rank": item.get("Rank")}
            for item in items
            if _hashtag_label(item)
        ]
        trace = Trace()
        try:
            topics = await _map_food_topics(database, llm, [{"hashtag": h["hashtag"], "views": h["views"]} for h in hashtags], trace)
        except (LLMUnavailable, json.JSONDecodeError):
            logger.warning("Food-topic mapping unavailable for %s; storing hashtags without topics", country_code)
            topics = {}
        trends = TrendRepo(database)
        for hashtag in hashtags:
            await trends.insert(
                country_id=countries[country_code],
                hashtag=hashtag["hashtag"],
                food_topic=topics.get(hashtag["hashtag"]),
                views=hashtag["views"],
                rank=int(hashtag["rank"]) if hashtag["rank"] is not None else None,
                fetched_at=fetched_at,
            )
        inserted[country_code] = len(hashtags)
        logger.info("Stored %d hashtags for %s (cost %s USD)", len(hashtags), country_code, trace.to_metadata()["trace"]["total_cost_usd"])
    return inserted


async def rank_explore(
    *,
    database: Database,
    llm: LLMClient,
    candidates: list[Row],
    customer_report: str,
    preferences: list[dict[str, str]],
    recent_restaurants: list[str],
    trends: list[dict[str, Any]],
) -> list[ExplorePick]:
    """LLM ranking over SQL candidates. Ids are validated against the candidates."""
    candidate_ids = {str(row["id"]): row["id"] for row in candidates}
    settings = await load_agent_settings(database, "trend")
    payload = {
        "CUSTOMER_REPORT": customer_report,
        "ACTIVE_PREFERENCES": preferences,
        "RECENT_RESTAURANTS": recent_restaurants,
        "TRENDS": trends,
        "CANDIDATES": [
            {"dish_id": str(row["id"]), "name": row["name"], "restaurant": row["restaurant_name"], "price": str(row["price"]),
             "category": row["category_name"], "vegetarian": row["is_vegetarian"], "spice_level": row["spice_level"]}
            for row in candidates
        ],
    }
    messages = [
        {"role": "system", "content": (PROMPTS_DIR / "explore_ranking.md").read_text(encoding="utf-8")},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
    message = await llm.complete(settings, messages, Trace(), json_output=True)
    picks = []
    for pick in json.loads(message.content or "{}").get("picks", []):
        dish_id = candidate_ids.get(str(pick.get("dish_id")))
        if dish_id and dish_id not in {existing.dish_id for existing in picks}:
            picks.append(ExplorePick(dish_id=dish_id, reason=str(pick.get("reason") or "").strip()[:120]))
    return picks[:MAX_EXPLORE_PICKS]
