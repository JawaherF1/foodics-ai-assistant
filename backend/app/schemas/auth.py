from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

Role = Literal["customer", "restaurant", "admin"]


class SessionUser(BaseModel):
    """The logged-in user, always loaded from the database by the session's user id."""

    id: UUID
    email: str
    full_name: str
    role: Role
    restaurant_id: UUID | None
    gender: Literal["male", "female"] | None
    birth_date: date | None
    country_id: UUID | None
    country_code: str | None
    country_name: str | None
    currency: str | None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    gender: Literal["male", "female"]
    birth_date: date
    country_code: Literal["SA", "EG", "KW", "AE"]
    allergen_codes: list[str] = Field(default_factory=list, max_length=20)


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


class EmailRequest(BaseModel):
    email: EmailStr


class RegisterResponse(BaseModel):
    email: str
    otp_sent: bool
