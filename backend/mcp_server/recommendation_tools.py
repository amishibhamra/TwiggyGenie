from typing import Annotated, Literal

from pydantic import Field
from mcp.server.fastmcp import FastMCP

from backend.mcp_server.commerce_client import (
    commerce_client
)

from backend.schemas.recommendation import (
    RecommendationResponse
)


def register_recommendation_tools(mcp: FastMCP):

    @mcp.tool()
    async def recommend_food(
        budget: Annotated[
            int | None,
            Field(gt=0)
        ] = None,

        allergens: list[str] | None = None,

        spice: Literal[
            "mild",
            "medium",
            "spicy"
        ] | None = None,

        cuisine: str | None = None,

        dish_name: str | None = None,

        restaurant_id: Annotated[
            str | None,
            Field(pattern=r"^R[0-9]{3}$")
        ] = None,

        address_id: Annotated[
            str | None,
            Field(
                pattern=r"^[0-9a-fA-F-]{36}$"
            )
        ] = None,

        quantity: Annotated[
            int,
            Field(ge=1, le=100)
        ] = 1,

        max_delivery_minutes: Annotated[
            int | None,
            Field(gt=0)
        ] = None,

        strict_spice: bool = False,

        limit: Annotated[
            int,
            Field(ge=1, le=50)
        ] = 10

    ) -> RecommendationResponse:
        """
        Recommend food using the custom Twiggy
        recommendation engine.

        The engine applies the authenticated
        user's saved city, dietary preferences
        and allergen restrictions.

        Additional allergens are combined with
        saved allergens and cannot remove them.

        Budget represents the total budget for
        the requested quantity.

        Delivery estimates use the selected or
        default delivery address.

        Use strict_spice when the requested
        spice category is a strict requirement.

        Returns ranked recommendations with
        dish IDs, restaurant IDs, prices,
        delivery estimates and safety details.

        This tool does not modify the cart
        or place an order.
        """

        data = {
            "quantity": quantity,
            "strict_spice": strict_spice,
            "limit": limit
        }

        optional_fields = {
            "budget": budget,
            "allergens": allergens,
            "spice": spice,
            "cuisine": cuisine,
            "dish_name": dish_name,
            "restaurant_id": restaurant_id,
            "address_id": address_id,
            "max_delivery_minutes": (
                max_delivery_minutes
            )
        }

        for key, value in optional_fields.items():

            if value is not None:
                data[key] = value

        result = await commerce_client.post(
            "/api/recommendations",
            data=data
        )

        return RecommendationResponse.model_validate(
            result
        )