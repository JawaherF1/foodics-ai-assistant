from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

PreferenceType = Literal["allergy", "like", "dislike", "diet", "budget"]


class Preference(BaseModel):
    id: UUID
    type: PreferenceType
    value: str
    source: Literal["chat", "form"]
    created_at: datetime
    allergen_id: UUID | None
    allergen_code: str | None
    allergen_name: str | None
    allergen_icon: str | None


class AddAllergyRequest(BaseModel):
    allergen_code: str = Field(min_length=2, max_length=40)
