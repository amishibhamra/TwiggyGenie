import asyncio
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamablehttp_client
)

from test_mcp_cart import call_tool


COMMERCE_URL = "http://127.0.0.1:8080"
MCP_URL = "http://127.0.0.1:8081/mcp"


async def prepare_cart(session):

    restaurants = await call_tool(
        session,
        "search_restaurants",
        {
            "max_price": 150,
            "limit": 5
        }
    )

    if isinstance(restaurants, dict):
        restaurants = [restaurants]

    assert restaurants

    dishes = await call_tool(
        session,
        "get_menu",
        {
            "restaurant_id": restaurants[0]["id"],
            "max_price": 150
        }
    )

    if isinstance(dishes, dict):
        dishes = [dishes]

    assert dishes

    dish = dishes[0]

    assert dish["veg_type"] == "veg"
    assert "peanut" not in dish["allergens"]

    cart = await call_tool(
        session,
        "add_to_cart",
        {
            "dish_id": dish["id"],
            "quantity": 1
        }
    )

    assert cart["total_items"] == 1

    return dish


async def main():

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{COMMERCE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Delhi",
                "budget": 500
            }
        )

        response.raise_for_status()
        token = response.json()["token"]

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            print("\nTEST 1: Reject empty order")

            result = await session.call_tool(
                "preview_order",
                arguments={}
            )

            assert result.isError
            print("PASSED")

            print("\nTEST 2: Prepare safe cart")

            dish = await prepare_cart(session)

            print("Selected:", dish["name"])
            print("PASSED")

            print("\nTEST 3: Preview order")

            preview = await call_tool(
                session,
                "preview_order"
            )

            confirmation_id = preview[
                "confirmation_id"
            ]

            assert confirmation_id
            assert preview["total"] == dish["price"]
            assert preview["requires_confirmation"]

            print("Total:", preview["total"])
            print(
                "Delivery ETA:",
                preview["estimated_delivery_minutes"]
            )

            print("PASSED")

            print("\nTEST 4: Reject unconfirmed order")

            result = await session.call_tool(
                "place_order",
                arguments={
                    "confirmation_id": confirmation_id,
                    "confirmed": False
                }
            )

            assert result.isError

            cart = await call_tool(
                session,
                "view_cart"
            )

            assert cart["total_items"] == 1

            print("PASSED")

            print("\nTEST 5: Place confirmed order")

            order = await call_tool(
                session,
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "confirmed": True
                }
            )

            order_id = order["order_id"]

            assert order_id
            assert order["status"] == "PLACED"
            assert order["total"] == preview["total"]

            print("Order ID:", order_id)
            print("PASSED")

            print("\nTEST 6: Reject duplicate placement")

            result = await session.call_tool(
                "place_order",
                arguments={
                    "confirmation_id": confirmation_id,
                    "confirmed": True
                }
            )

            assert result.isError
            print("PASSED")

            print("\nTEST 7: Verify cart cleared")

            cart = await call_tool(
                session,
                "view_cart"
            )

            assert cart["total_items"] == 0

            print("PASSED")

            print("\nTEST 8: Track order")

            tracking = await call_tool(
                session,
                "track_order",
                {"order_id": order_id}
            )

            assert tracking["order_id"] == order_id

            print("Status:", tracking["status"])
            print("PASSED")

            print("\nTEST 9: Retrieve order history")

            history = await call_tool(
                session,
                "get_order_history"
            )

            assert history["total_orders"] == 1

            print("PASSED")

            print("\nTEST 10: Cancel a fresh order")

            await prepare_cart(session)

            second_preview = await call_tool(
                session,
                "preview_order"
            )

            second_order = await call_tool(
                session,
                "place_order",
                {
                    "confirmation_id": second_preview[
                        "confirmation_id"
                    ],
                    "confirmed": True
                }
            )

            cancelled = await call_tool(
                session,
                "cancel_order",
                {
                    "order_id": second_order["order_id"]
                }
            )

            assert cancelled["status"] == "CANCELLED"

            print("PASSED")

            print("\nAll 10 MCP order tests passed.")


if __name__ == "__main__":
    asyncio.run(main())