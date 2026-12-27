from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator
)


IntentType = Literal[
    "recommend_food",
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "update_cart_item",
    "remove_cart_item",
    "clear_cart",
    "preview_order",
    "confirm_order",
    "track_order",
    "cancel_order",
    "get_order_history",
    "clarify",
    "general"
]


class FoodIntent(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    intent: IntentType

    diet: Literal[
        "veg",
        "jain",
        "eggetarian",
        "nonveg"
    ] | None = None

    budget: int | None = Field(
        default=None,
        gt=0
    )

    spice: Literal[
        "mild",
        "medium",
        "spicy"
    ] | None = None

    allergens: list[str] = Field(
        default_factory=list
    )

    cuisine: str | None = None

    dish_name: str | None = None

    restaurant_name: str | None = None

    quantity: int | None = Field(
        default=None,
        ge=1,
        le=100
    )

    max_delivery_minutes: int | None = Field(
        default=None,
        gt=0
    )

    reference: str | None = None

    clarification_question: str | None = None

    @field_validator("diet", mode="before")
    @classmethod
    def normalize_diet(cls, value):

        if value is None:
            return None

        value = str(value).strip().lower()

        mapping = {
            "vegetarian": "veg",
            "non-vegetarian": "nonveg",
            "non vegetarian": "nonveg",
            "non-veg": "nonveg",
            "eggitarian": "eggetarian"
        }

        return mapping.get(value, value)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values):

        mapping = {
            "peanuts": "peanut",
            "groundnuts": "peanut",
            "groundnut": "peanut",
            "milk": "dairy",
            "eggs": "egg",
            "tree nuts": "tree_nut",
            "tree nut": "tree_nut",
            "tree_nuts": "tree_nut"
        }

        normalized = set()

        for value in values:

            value = value.strip().lower()

            value = mapping.get(value, value)

            if value:
                normalized.add(value)

        return sorted(normalized)