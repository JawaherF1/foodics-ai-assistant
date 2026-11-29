import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.core.auth import get_database, require_role
from app.core.database import Database
from app.schemas.auth import SessionUser
from app.schemas.cart import AddCartItemRequest, Cart, CartNotesRequest, PastOrder, PlacedOrder, UpdateCartItemRequest
from app.services import cart_service, conversation_service, explore_service

router = APIRouter(tags=["cart"])
customer = require_role("customer")


@router.get("/cart", response_model=Cart)
async def get_cart(user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> Cart:
    return await cart_service.get_cart(database, user)


@router.post("/cart/items", response_model=Cart)
async def add_item(
    body: AddCartItemRequest, user: SessionUser = Depends(customer), database: Database = Depends(get_database)
) -> Cart:
    return await cart_service.add_item(database, user, body.dish_id, body.quantity)


@router.patch("/cart/items/{item_id}", response_model=Cart)
async def update_item(
    item_id: UUID,
    body: UpdateCartItemRequest,
    user: SessionUser = Depends(customer),
    database: Database = Depends(get_database),
) -> Cart:
    return await cart_service.update_item(database, user, item_id, body.quantity, body.modification_note)


@router.delete("/cart/items/{item_id}", response_model=Cart)
async def remove_item(item_id: UUID, user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> Cart:
    return await cart_service.remove_item(database, user, item_id)


@router.delete("/cart", response_model=Cart)
async def clear_cart(user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> Cart:
    return await cart_service.clear_cart(database, user)


@router.patch("/cart", response_model=Cart)
async def set_notes(
    body: CartNotesRequest, user: SessionUser = Depends(customer), database: Database = Depends(get_database)
) -> Cart:
    return await cart_service.set_notes(database, user, body.notes)


@router.post("/cart/checkout", response_model=PlacedOrder)
async def checkout(request: Request, user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> PlacedOrder:
    placed_order = await cart_service.checkout(database, user)
    explore_service.invalidate(user.id)
    task = asyncio.create_task(
        conversation_service.close_open_conversation_quietly(database, request.app.state.llm, user)
    )
    request.app.state.background_tasks.add(task)
    task.add_done_callback(request.app.state.background_tasks.discard)
    return placed_order


@router.get("/orders", response_model=list[PastOrder])
async def past_orders(user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> list[PastOrder]:
    return await cart_service.list_past_orders(database, user)
