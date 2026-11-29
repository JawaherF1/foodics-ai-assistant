from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.auth import get_database, require_role
from app.core.database import Database
from app.schemas.auth import SessionUser
from app.schemas.owner import AvailabilityRequest, KnownIngredient, NewDishRequest, OwnerDishDetail, OwnerRestaurant
from app.services import owner_service

router = APIRouter(prefix="/owner", tags=["owner"])
owner = require_role("restaurant")


@router.get("/restaurant", response_model=OwnerRestaurant)
async def restaurant(user: SessionUser = Depends(owner), database: Database = Depends(get_database)) -> OwnerRestaurant:
    return await owner_service.get_restaurant(database, user)


@router.post("/dishes", response_model=OwnerRestaurant, status_code=201)
async def add_dish(
    body: NewDishRequest, user: SessionUser = Depends(owner), database: Database = Depends(get_database)
) -> OwnerRestaurant:
    return await owner_service.add_dish(database, user, body)


@router.patch("/dishes/{dish_id}/availability", response_model=OwnerRestaurant)
async def set_availability(
    dish_id: UUID, body: AvailabilityRequest, user: SessionUser = Depends(owner), database: Database = Depends(get_database)
) -> OwnerRestaurant:
    return await owner_service.set_availability(database, user, dish_id, body.is_available)


@router.get("/ingredients", response_model=list[KnownIngredient])
async def ingredients(_: SessionUser = Depends(owner), database: Database = Depends(get_database)) -> list[KnownIngredient]:
    return await owner_service.list_ingredients(database)


@router.get("/dishes/{dish_id}", response_model=OwnerDishDetail)
async def dish(dish_id: UUID, user: SessionUser = Depends(owner), database: Database = Depends(get_database)) -> OwnerDishDetail:
    return await owner_service.get_dish(database, user, dish_id)


@router.put("/dishes/{dish_id}", response_model=OwnerRestaurant)
async def update_dish(
    dish_id: UUID, body: NewDishRequest, user: SessionUser = Depends(owner), database: Database = Depends(get_database)
) -> OwnerRestaurant:
    return await owner_service.update_dish(database, user, dish_id, body)


@router.delete("/dishes/{dish_id}", response_model=OwnerRestaurant)
async def delete_dish(dish_id: UUID, user: SessionUser = Depends(owner), database: Database = Depends(get_database)) -> OwnerRestaurant:
    return await owner_service.delete_dish(database, user, dish_id)
