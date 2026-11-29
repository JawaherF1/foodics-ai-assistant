from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class CartItem(BaseModel):
    id: UUID
    dish_id: UUID
    dish_name: str
    unit_price: Decimal
    quantity: int
    modification_note: str | None
    image_url: str | None
    allergy_warnings: list[str]


class Cart(BaseModel):
    id: UUID | None
    restaurant_id: UUID | None
    restaurant_name: str | None
    restaurant_logo_url: str | None
    currency: str | None
    notes: str | None
    items: list[CartItem]
    subtotal: Decimal


class AddCartItemRequest(BaseModel):
    dish_id: UUID
    quantity: int = Field(default=1, ge=1, le=50)


class UpdateCartItemRequest(BaseModel):
    quantity: int | None = Field(default=None, ge=1, le=50)
    modification_note: str | None = Field(default=None, max_length=300)


class CartNotesRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=500)


class PlacedOrder(BaseModel):
    id: UUID
    total: Decimal
    currency: str
    placed_at: datetime


class PastOrderItem(BaseModel):
    dish_name: str
    quantity: int
    unit_price: Decimal
    modification_note: str | None


class PastOrder(BaseModel):
    id: UUID
    status: Literal["placed", "preparing", "completed", "cancelled"]
    total: Decimal
    currency: str
    notes: str | None
    placed_at: datetime | None
    restaurant_name: str
    restaurant_logo_url: str | None
    items: list[PastOrderItem]
