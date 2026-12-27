from typing import Annotated
from uuid import UUID

from pydantic import Field
from mcp.server.fastmcp import FastMCP

from backend.mcp_server.commerce_client import (
    commerce_client
)

from backend.schemas.restaurant import (
    RestaurantResponse,
    DishResponse
)

from backend.schemas.cart import (
    CartResponse
)

from backend.schemas.order import (
    OrderPreviewResponse,
    OrderResponse,
    OrderTrackingResponse,
    OrderHistoryResponse
)


def register_commerce_tools(mcp: FastMCP):

    @mcp.tool()
    async def search_restaurants(
        cuisine: str | None = None,
        name: str | None = None,
        min_rating: Annotated[
            float, Field(ge=0, le=5)
        ] = 0,
        max_price: Annotated[
            int | None, Field(ge=0)
        ] = None,
        limit: Annotated[
            int, Field(ge=1, le=100)
        ] = 20
    ) -> list[RestaurantResponse]:
        """
        Search open restaurants in the authenticated
        user's city.

        Applies saved diet, allergens and applicable
        dish price limits.
        """

        params = {
            "min_rating": min_rating,
            "limit": limit
        }

        if cuisine is not None:
            params["cuisine"] = cuisine

        if name is not None:
            params["name"] = name

        if max_price is not None:
            params["max_price"] = max_price

        result = await commerce_client.get(
            "/api/restaurants",
            params=params
        )

        return [
            RestaurantResponse.model_validate(item)
            for item in result
        ]

    @mcp.tool()
    async def get_menu(
        restaurant_id: Annotated[
            str, Field(pattern=r"^R[0-9]{3}$")
        ],
        max_price: Annotated[
            int | None, Field(ge=0)
        ] = None,
        max_spice: Annotated[
            int, Field(ge=0, le=5)
        ] = 5,
        min_rating: Annotated[
            float, Field(ge=0, le=5)
        ] = 0
    ) -> list[DishResponse]:
        """
        Retrieve dishes from a restaurant, filtered
        by the user's saved diet and allergens.
        """

        params = {
            "max_spice": max_spice,
            "min_rating": min_rating
        }

        if max_price is not None:
            params["max_price"] = max_price

        result = await commerce_client.get(
            f"/api/restaurants/{restaurant_id}/menu",
            params=params
        )

        return [
            DishResponse.model_validate(item)
            for item in result
        ]

    @mcp.tool()
    async def add_to_cart(
        dish_id: Annotated[
            str, Field(pattern=r"^D[0-9]{4}$")
        ],
        quantity: Annotated[
            int, Field(ge=1, le=100)
        ] = 1
    ) -> CartResponse:
        """
        Add a validated dish to the user's cart.

        Use a dish ID returned by a menu or
        recommendation tool.

        Adding food does not place an order.
        """

        result = await commerce_client.post(
            "/api/cart/items",
            data={
                "dish_id": dish_id,
                "quantity": quantity
            }
        )

        return CartResponse.model_validate(result)

    @mcp.tool()
    async def view_cart() -> CartResponse:
        """
        Retrieve cart items, quantities, prices,
        subtotal, budget and safety warnings.
        """

        result = await commerce_client.get(
            "/api/cart"
        )

        return CartResponse.model_validate(result)

    @mcp.tool()
    async def update_cart_item(
        item_id: UUID,
        quantity: Annotated[
            int, Field(ge=1, le=100)
        ]
    ) -> CartResponse:
        """
        Set an existing cart item's total quantity.

        Use the cart item ID, not the dish ID.
        """

        result = await commerce_client.patch(
            f"/api/cart/items/{item_id}",
            data={
                "quantity": quantity
            }
        )

        return CartResponse.model_validate(result)

    @mcp.tool()
    async def remove_cart_item(
        item_id: UUID
    ) -> CartResponse:
        """
        Remove a particular item from the
        authenticated user's cart.
        """

        result = await commerce_client.delete(
            f"/api/cart/items/{item_id}"
        )

        return CartResponse.model_validate(result)


    @mcp.tool()
    async def swap_cart_item(
        item_id: Annotated[
            str, Field(min_length=1, max_length=36)
        ],
        dish_id: Annotated[
            str, Field(pattern=r"^D[0-9]{4}$")
        ],
        expected_version: Annotated[
            int, Field(ge=0)
        ],
        budget: Annotated[
            int | None, Field(ge=1)
        ] = None
    ) -> CartResponse:
        """
        Replace a cart item atomically with another
        eligible dish while preserving its quantity.
        """

        result = await commerce_client.post(
            f"/api/cart/items/{item_id}/swap",
            data={
                "dish_id": dish_id,
                "expected_version": expected_version,
                "budget": budget
            }
        )

        return CartResponse.model_validate(result)

    @mcp.tool()
    async def clear_cart() -> CartResponse:
        """
        Empty the cart only when explicitly
        requested by the user.
        """

        result = await commerce_client.delete(
            "/api/cart"
        )

        return CartResponse.model_validate(result)

    @mcp.tool()
    async def preview_order(
        address_id: UUID | None = None,
        budget: Annotated[
            int | None, Field(gt=0)
        ] = None
    ) -> OrderPreviewResponse:
        """
        Preview the current order without placing it.

        Returns items, total price, delivery address,
        delivery estimate and confirmation ID.

        Use an explicit budget only when supplied
        or approved by the user.

        Show the preview and wait for approval.
        """

        data = {}

        if address_id is not None:
            data["address_id"] = str(address_id)

        if budget is not None:
            data["budget"] = budget

        result = await commerce_client.post(
            "/api/orders/preview",
            data=data
        )

        return OrderPreviewResponse.model_validate(
            result
        )

    @mcp.tool()
    async def place_order(
        confirmation_id: UUID,
        confirmed: bool = False,
        extra_confirmed: bool = False
    ) -> OrderResponse:
        """
        Place an order using a valid confirmation ID.

        Call only after explicit user approval.

        Orders above Rs. 2000 require additional
        confirmation.

        Never automatically retry uncertain
        order placement.
        """

        if not confirmed:
            raise ValueError(
                "Explicit user confirmation is required."
            )

        result = await commerce_client.post(
            "/api/orders/place",
            data={
                "confirmation_id": str(
                    confirmation_id
                ),
                "confirmed": confirmed,
                "extra_confirmed": extra_confirmed
            }
        )

        return OrderResponse.model_validate(result)

    @mcp.tool()
    async def track_order(
        order_id: UUID
    ) -> OrderTrackingResponse:
        """
        Retrieve the user's current order status,
        status history and cancellation eligibility.
        """

        result = await commerce_client.get(
            f"/api/orders/{order_id}"
        )

        return OrderTrackingResponse.model_validate(
            result
        )

    @mcp.tool()
    async def cancel_order(
        order_id: UUID
    ) -> OrderTrackingResponse:
        """
        Cancel an order only when requested
        by the user.

        The backend validates cancellation
        eligibility.
        """

        result = await commerce_client.post(
            f"/api/orders/{order_id}/cancel"
        )

        return OrderTrackingResponse.model_validate(
            result
        )

    @mcp.tool()
    async def get_order_history() -> OrderHistoryResponse:
        """
        Retrieve the authenticated user's
        current and previous orders.
        """

        result = await commerce_client.get(
            "/api/orders"
        )

        return OrderHistoryResponse.model_validate(
            result
        )