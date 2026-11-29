from decimal import Decimal

from pydantic import BaseModel, Field, HttpUrl

from app.schemas.catalog import DishCard


class NewIngredient(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    is_removable: bool = False
    # Allergens this ingredient carries. Existing ingredients keep their known allergens as well.
    allergen_codes: list[str] = Field(default_factory=list, max_length=9)


class NewDishRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    category_name: str = Field(min_length=1, max_length=60)
    price: Decimal = Field(ge=0, le=100000, decimal_places=2)
    image_url: HttpUrl | None = None
    is_vegetarian: bool = False
    spice_level: int = Field(default=0, ge=0, le=3)
    allows_modification: bool = True
    ingredients: list[NewIngredient] = Field(min_length=1, max_length=40)


class KnownIngredient(BaseModel):
    name: str
    allergen_codes: list[str]


class AvailabilityRequest(BaseModel):
    is_available: bool


class OwnerDishDetail(BaseModel):
    id: str
    name: str
    description: str | None
    category_name: str
    price: Decimal
    image_url: str | None
    is_vegetarian: bool
    spice_level: int
    allows_modification: bool
    is_available: bool
    ingredients: list[NewIngredient]


class OwnerRestaurant(BaseModel):
    id: str
    name: str
    logo_url: str | None
    cuisine_name: str
    country_code: str
    currency: str
    categories: list[str]
    dishes: list[DishCard]
