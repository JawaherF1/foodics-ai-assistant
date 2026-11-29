from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from uuid import UUID

from psycopg.errors import UniqueViolation

from app.core.database import Database
from app.core.errors import AppError
from app.core.prompt_store import PromptStore, PromptStoreError
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.settings_repo import SettingsRepo
from app.repositories.trace_repo import TraceRepo
from app.repositories.user_repo import UserRepo
from app.schemas.admin import (
    AdminRestaurant,
    AgentSettingsUpdate,
    AgentSettingsView,
    BusinessStats,
    DailyTraces,
    NewRestaurantRequest,
    Overview,
    PromptView,
    TraceSummary,
)
from app.schemas.catalog import Cuisine


async def overview(database: Database, days: int) -> Overview:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    traces = TraceRepo(database)
    return Overview(
        days=days,
        traces=TraceSummary(**await traces.summary(since)),
        daily=[DailyTraces(**row) for row in await traces.daily(since)],
        business=[BusinessStats(**row) for row in await traces.business(since)],
    )


async def list_agent_settings(database: Database) -> list[AgentSettingsView]:
    return [AgentSettingsView(**row) for row in await SettingsRepo(database).list_all()]


async def update_agent_settings(database: Database, agent: str, update: AgentSettingsUpdate) -> list[AgentSettingsView]:
    """Admin edits are marked updated_by='admin', which the manager never overrides."""
    updated = await SettingsRepo(database).update(
        agent=agent,
        model=update.model,
        temperature=update.temperature,
        top_p=update.top_p,
        max_tokens=update.max_tokens,
        summaries_count=update.summaries_count,
        updated_by="admin",
    )
    if not updated:
        raise AppError(404, "agent_not_found", "الوكيل غير موجود.")
    return await list_agent_settings(database)


async def get_prompt(store: PromptStore, name: str) -> PromptView:
    try:
        content = store.read(name)
        history = [asdict(commit) for commit in await store.history(name)]
    except PromptStoreError as error:
        raise AppError(422, "invalid_prompt", str(error)) from error
    return PromptView(name=name, content=content, history=history)


async def update_prompt(store: PromptStore, name: str, content: str) -> PromptView:
    try:
        await store.write(name, content, author="admin", message=f"Admin edit of {name}")
    except PromptStoreError as error:
        raise AppError(422, "invalid_prompt", str(error)) from error
    return await get_prompt(store, name)


async def rollback_prompt(store: PromptStore, name: str, sha: str) -> PromptView:
    try:
        await store.revert(sha, author="admin", message=f"Admin rollback of {sha[:8]} ({name})")
    except PromptStoreError as error:
        raise AppError(409, "rollback_failed", "تعذّر التراجع عن هذا التغيير.") from error
    return await get_prompt(store, name)


async def list_restaurants(database: Database) -> list[AdminRestaurant]:
    return [
        AdminRestaurant(**{**row, "id": str(row["id"])}) for row in await RestaurantRepo(database).list_all_for_admin()
    ]


async def list_cuisines(database: Database) -> list[Cuisine]:
    return [Cuisine(**row) for row in await RestaurantRepo(database).list_all_cuisines()]


async def add_restaurant(database: Database, request: NewRestaurantRequest) -> list[AdminRestaurant]:
    """Creates the restaurant and its owner account together (one transaction)."""
    owner_email = request.owner_email.strip().lower()
    try:
        async with database.transaction() as tx:
            restaurants = RestaurantRepo(tx)
            countries = {row["code"]: row["id"] for row in await restaurants.list_countries()}
            country_id = countries[request.country_code]
            if await restaurants.find_restaurant_id(request.name.strip(), country_id):
                raise AppError(409, "restaurant_exists", "يوجد مطعم بنفس الاسم في هذه الدولة.")
            if await UserRepo(tx).email_exists(owner_email):
                raise AppError(409, "email_taken", "بريد صاحب المطعم مستخدم في حساب آخر.")
            restaurant_id = await restaurants.insert_restaurant(
                request.name.strip(), UUID(request.cuisine_id), country_id, str(request.logo_url) if request.logo_url else None
            )
            await UserRepo(tx).create_restaurant_owner(
                email=owner_email,
                password=request.owner_password,
                full_name=request.owner_name.strip(),
                restaurant_id=restaurant_id,
                country_id=country_id,
            )
    except UniqueViolation:
        raise AppError(409, "email_taken", "بريد صاحب المطعم مستخدم في حساب آخر.") from None
    return await list_restaurants(database)


async def delete_restaurant(database: Database, restaurant_id: UUID) -> list[AdminRestaurant]:
    async with database.transaction() as tx:
        restaurants = RestaurantRepo(tx)
        if await restaurants.has_orders(restaurant_id):
            raise AppError(409, "restaurant_in_use", "لا يمكن حذف مطعم لديه طلبات، حفاظًا على سجل الطلبات.")
        if not await restaurants.delete(restaurant_id):
            raise AppError(404, "restaurant_not_found", "المطعم غير موجود.")
    return await list_restaurants(database)
