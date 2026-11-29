from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.auth import get_database, require_role
from app.core.database import Database
from app.schemas.auth import SessionUser
from app.schemas.catalog import Allergen, Country, Cuisine, DishDetail, RestaurantList, RestaurantMenu
from app.services import catalog_service

public_router = APIRouter(prefix="/meta", tags=["meta"])
router = APIRouter(tags=["catalog"])
customer = require_role("customer")


@public_router.get("/countries", response_model=list[Country])
async def countries(database: Database = Depends(get_database)) -> list[Country]:
    return await catalog_service.list_countries(database)


@public_router.get("/allergens", response_model=list[Allergen])
async def allergens(database: Database = Depends(get_database)) -> list[Allergen]:
    return await catalog_service.list_allergens(database)


@router.get("/cuisines", response_model=list[Cuisine])
async def cuisines(user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> list[Cuisine]:
    return await catalog_service.list_cuisines(database, user)


@router.get("/restaurants", response_model=RestaurantList)
async def restaurants(
    cuisine_id: UUID | None = None,
    user: SessionUser = Depends(customer),
    database: Database = Depends(get_database),
) -> RestaurantList:
    return await catalog_service.list_restaurants(database, user, cuisine_id)


@router.get("/restaurants/{restaurant_id}/menu", response_model=RestaurantMenu)
async def menu(
    restaurant_id: UUID, user: SessionUser = Depends(customer), database: Database = Depends(get_database)
) -> RestaurantMenu:
    return await catalog_service.get_menu(database, user, restaurant_id)


@router.get("/dishes/{dish_id}", response_model=DishDetail)
async def dish(dish_id: UUID, user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> DishDetail:
    return await catalog_service.get_dish(database, user, dish_id)
