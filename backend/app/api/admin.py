from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.core.auth import get_database, require_role
from app.core.database import Database
from app.schemas.admin import (
    AdminRestaurant,
    AgentName,
    AgentSettingsUpdate,
    AgentSettingsView,
    NewRestaurantRequest,
    Overview,
    PromptUpdate,
    PromptView,
)
from app.schemas.catalog import Cuisine
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_role("admin"))])


@router.get("/overview", response_model=Overview)
async def overview(days: int = Query(default=14, ge=1, le=90), database: Database = Depends(get_database)) -> Overview:
    return await admin_service.overview(database, days)


@router.get("/agent-settings", response_model=list[AgentSettingsView])
async def agent_settings(database: Database = Depends(get_database)) -> list[AgentSettingsView]:
    return await admin_service.list_agent_settings(database)


@router.put("/agent-settings/{agent}", response_model=list[AgentSettingsView])
async def update_agent_settings(
    agent: AgentName, body: AgentSettingsUpdate, database: Database = Depends(get_database)
) -> list[AgentSettingsView]:
    return await admin_service.update_agent_settings(database, agent, body)


@router.get("/prompts", response_model=list[str])
async def prompts(request: Request) -> list[str]:
    return request.app.state.prompt_store.list_names()


@router.get("/prompts/{name}", response_model=PromptView)
async def get_prompt(name: str, request: Request) -> PromptView:
    return await admin_service.get_prompt(request.app.state.prompt_store, name)


@router.put("/prompts/{name}", response_model=PromptView)
async def update_prompt(name: str, body: PromptUpdate, request: Request) -> PromptView:
    return await admin_service.update_prompt(request.app.state.prompt_store, name, body.content)


@router.post("/prompts/{name}/rollback/{sha}", response_model=PromptView)
async def rollback_prompt(name: str, sha: str, request: Request) -> PromptView:
    return await admin_service.rollback_prompt(request.app.state.prompt_store, name, sha)


@router.get("/cuisines", response_model=list[Cuisine])
async def cuisines(database: Database = Depends(get_database)) -> list[Cuisine]:
    return await admin_service.list_cuisines(database)


@router.get("/restaurants", response_model=list[AdminRestaurant])
async def restaurants(database: Database = Depends(get_database)) -> list[AdminRestaurant]:
    return await admin_service.list_restaurants(database)


@router.post("/restaurants", response_model=list[AdminRestaurant], status_code=201)
async def add_restaurant(body: NewRestaurantRequest, database: Database = Depends(get_database)) -> list[AdminRestaurant]:
    return await admin_service.add_restaurant(database, body)


@router.delete("/restaurants/{restaurant_id}", response_model=list[AdminRestaurant])
async def delete_restaurant(restaurant_id: UUID, database: Database = Depends(get_database)) -> list[AdminRestaurant]:
    return await admin_service.delete_restaurant(database, restaurant_id)

