from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class Country(BaseModel):
    code: str
    name: str
    currency: str


class Cuisine(BaseModel):
    id: UUID
    name: str
    icon: str | None


class Allergen(BaseModel):
    id: UUID
    code: str
    name: str
    icon: str | None


class RestaurantCard(BaseModel):
    id: UUID
    name: str
    logo_url: str | None
    cuisine_id: UUID
    cuisine_name: str
    cuisine_icon: str | None


class RestaurantList(BaseModel):
    restaurants: list[RestaurantCard]
    # Set when the cart holds items: only this restaurant is shown until the cart is cleared.
    locked_to_restaurant_id: UUID | None


class DishCard(BaseModel):
    id: UUID
    name: str
    description: str | None
    price: Decimal
    currency: str
    image_url: str | None
    is_vegetarian: bool
    spice_level: int
    is_available: bool
    restaurant_id: UUID
    restaurant_name: str
    restaurant_logo_url: str | None
    category_name: str
    allergen_codes: list[str]
    # Names of this customer's active allergens found in the dish. A warning, never a block.
    allergy_warnings: list[str]
    # Why the dish is suggested (Explore screen only).
    reason: str | None = None


class MenuCategory(BaseModel):
    name: str
    dishes: list[DishCard]


class RestaurantMenu(BaseModel):
    restaurant: RestaurantCard
    categories: list[MenuCategory]


class ExplorePage(BaseModel):
    dishes: list[DishCard]
    has_more: bool


class Ingredient(BaseModel):
    name: str
    is_removable: bool


class DishDetail(DishCard):
    ingredients: list[Ingredient]
