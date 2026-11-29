from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.catalog import DishCard


class ChatMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    restaurant_id: UUID | None = None


class ChatReply(BaseModel):
    conversation_id: UUID
    reply: str
    dishes: list[DishCard]
    allergy_warnings: list[str]
    cart_changed: bool
    preferences_changed: bool
    is_fallback: bool


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    dishes: list[DishCard]
    allergy_warnings: list[str]


class ChatHistory(BaseModel):
    conversation_id: UUID | None
    messages: list[ChatHistoryMessage]
