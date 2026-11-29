from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, HttpUrl

AgentName = Literal["chat", "safety", "trend", "manager", "segment"]


class TraceSummary(BaseModel):
    replies: int
    avg_latency_ms: Decimal | None
    p95_latency_ms: Decimal | None
    prompt_tokens: int
    completion_tokens: int
    cost_usd: Decimal
    safety_flagged_replies: int
    safety_rejections: int
    replies_with_errors: int
    fallback_replies: int


class DailyTraces(BaseModel):
    day: date
    replies: int
    avg_latency_ms: Decimal | None
    cost_usd: Decimal
    safety_rejections: int
    errors: int


class BusinessStats(BaseModel):
    currency: str
    orders: int
    average_bill: Decimal
    revenue: Decimal


class Overview(BaseModel):
    days: int
    traces: TraceSummary
    daily: list[DailyTraces]
    business: list[BusinessStats]


class AgentSettingsView(BaseModel):
    agent: AgentName
    model: str
    temperature: Decimal | None
    top_p: Decimal | None
    max_tokens: int | None
    summaries_count: int
    updated_by: Literal["admin", "manager"]
    updated_at: datetime


class AgentSettingsUpdate(BaseModel):
    model: str = Field(min_length=2, max_length=60, pattern=r"^[a-zA-Z0-9.\-_]+$")
    temperature: Decimal | None = Field(default=None, ge=0, le=2)
    top_p: Decimal | None = Field(default=None, ge=0, le=1)
    max_tokens: int | None = Field(default=None, gt=0, le=32000)
    summaries_count: int = Field(ge=0, le=20)


class PromptView(BaseModel):
    name: str
    content: str | None
    history: list[dict[str, Any]]


class PromptUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=50000)


class AdminRestaurant(BaseModel):
    id: str
    name: str
    logo_url: str | None
    country_code: str
    cuisine_name: str
    dish_count: int
    order_count: int
    owner_emails: list[str]


class NewRestaurantRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    country_code: Literal["SA", "EG", "KW", "AE"]
    cuisine_id: str
    logo_url: HttpUrl | None = None
    owner_name: str = Field(min_length=2, max_length=100)
    owner_email: EmailStr
    owner_password: str = Field(min_length=8, max_length=200)
