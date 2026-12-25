
from datetime import datetime

from pydantic import BaseModel, Field

from backend.schemas.cart import CartItemResponse


class PreviewOrderRequest(BaseModel):

    address_id: str | None = None

    budget: int | None = Field(
        default=None,
        gt=0
    )


class DeliveryAddressResponse(BaseModel):

    id: str

    label: str

    address: str

    city: str

    latitude: float

    longitude: float


class OrderPreviewResponse(BaseModel):

    confirmation_id: str

    cart_id: str

    cart_version: int

    items: list[CartItemResponse]

    total_items: int

    subtotal: int

    total: int

    budget: int

    within_budget: bool

    delivery_address: DeliveryAddressResponse

    estimated_delivery_minutes: int

    expires_at: datetime

    requires_confirmation: bool = True

    requires_extra_confirmation: bool

    message: str


class PlaceOrderRequest(BaseModel):

    confirmation_id: str = Field(
        min_length=1,
        max_length=36
    )

    confirmed: bool = False

    extra_confirmed: bool = False

class OrderItemResponse(BaseModel):

    dish_id: str

    dish_name: str

    quantity: int

    unit_price: int

    total_price: int


class OrderResponse(BaseModel):

    order_id: str

    confirmation_id: str

    status: str

    items: list[OrderItemResponse]

    total: int

    delivery_address: DeliveryAddressResponse

    estimated_delivery_minutes: int

    created_at: datetime

    message: str

class OrderStatusHistoryResponse(BaseModel):

    status: str

    timestamp: datetime


class OrderTrackingResponse(OrderResponse):

    status_history: list[OrderStatusHistoryResponse]

    can_cancel: bool

    simulation_elapsed_seconds: int

    simulation_remaining_seconds: int


class OrderHistoryResponse(BaseModel):

    total_orders: int

    orders: list[OrderTrackingResponse]
