
from typing import Literal

from pydantic import BaseModel, Field


class RecommendationRequest(BaseModel):

    budget: int | None = Field(
        default=None, gt=0
    )

    allergens: list[str] = Field(
        default_factory=list
    )

    spice: Literal[
        "mild", "medium", "spicy"
    ] | None = None

    cuisine: str | None = None

    dish_name: str | None = None

    restaurant_id: str | None = None

    address_id: str | None = None

    quantity: int = Field(
        default=1, ge=1, le=100
    )

    max_delivery_minutes: int | None = Field(
        default=None, gt=0
    )

    strict_spice: bool = False

    limit: int = Field(
        default=10, ge=1, le=50
    )


class DeliveryEstimate(BaseModel):

    distance_km: float

    delivery_minutes: int


class RecommendedDish(BaseModel):

    dish_id: str

    dish_name: str

    restaurant_id: str

    restaurant_name: str

    city: str

    cuisine: str

    veg_type: str

    jain_friendly: bool

    allergens: list[str]

    price: float

    quantity: int

    total_price: float

    spice_level: int

    spice_category: str

    prep_minutes: int

    dish_rating: float

    restaurant_rating: float

    recommendation_score: float

    delivery: DeliveryEstimate | None = None


class RecommendationResponse(BaseModel):

    city: str

    total_candidates: int

    eligible_dishes: int

    returned_dishes: int

    rejection_summary: dict[str, int]

    recommendations: list[RecommendedDish]
