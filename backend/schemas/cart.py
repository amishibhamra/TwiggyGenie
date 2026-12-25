
from pydantic import BaseModel, Field


class AddCartItemRequest(BaseModel):

    dish_id: str = Field(
        min_length=1,
        max_length=20
    )

    quantity: int = Field(
        default=1,
        ge=1,
        le=100
    )


class UpdateCartItemRequest(BaseModel):

    quantity: int = Field(
        ge=1,
        le=100
    )


class CartItemResponse(BaseModel):

    id: str

    dish_id: str

    dish_name: str

    restaurant_id: str

    restaurant_name: str

    quantity: int

    unit_price: int

    total_price: int

    veg_type: str

    jain_friendly: bool

    allergens: list[str]


class CartResponse(BaseModel):

    cart_id: str

    version: int

    items: list[CartItemResponse]

    total_items: int

    subtotal: int

    budget: int

    within_budget: bool

    budget_remaining: int

    requires_extra_confirmation: bool

    warnings: list[str]
