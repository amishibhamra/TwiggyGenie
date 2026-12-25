import asyncio
import httpx

from mcp import ClientSession

from mcp.client.streamable_http import (
    streamablehttp_client
)

from test_mcp_cart import call_tool


COMMERCE_URL = "http://127.0.0.1:8080"
MCP_URL = "http://127.0.0.1:8081/mcp"


async def main():

    print("Creating evaluation user...")

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{COMMERCE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 300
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

            print("\nTEST 1: Basic recommendations")

            result = await call_tool(
                session,
                "recommend_food",
                {
                    "budget": 300,
                    "limit": 10
                }
            )

            dishes = result["recommendations"]

            assert len(dishes) > 0

            for dish in dishes:

                assert dish["veg_type"] == "veg"
                assert "peanut" not in dish["allergens"]
                assert dish["total_price"] <= 300

                print(
                    dish["dish_name"],
                    dish["total_price"]
                )

            print("PASSED")

            print("\nTEST 2: Spicy food within 30 minutes")

            result = await call_tool(
                session,
                "recommend_food",
                {
                    "budget": 300,
                    "spice": "spicy",
                    "strict_spice": True,
                    "max_delivery_minutes": 30,
                    "limit": 10
                }
            )

            dishes = result["recommendations"]

            print("Matching dishes:", len(dishes))

            for dish in dishes:

                assert dish["veg_type"] == "veg"
                assert "peanut" not in dish["allergens"]
                assert dish["total_price"] <= 300

                assert dish["spice_category"] == "spicy"

                assert dish["delivery"] is not None

                assert (
                    dish["delivery"]["delivery_minutes"]
                    <= 30
                )

                print(
                    dish["dish_name"],
                    dish["total_price"],
                    dish["delivery"]["delivery_minutes"]
                )

            print("PASSED")

            print("\nTEST 3: Additional dairy restriction")

            result = await call_tool(
                session,
                "recommend_food",
                {
                    "allergens": ["dairy"],
                    "budget": 300,
                    "limit": 20
                }
            )

            dishes = result["recommendations"]

            for dish in dishes:

                assert "peanut" not in dish["allergens"]
                assert "dairy" not in dish["allergens"]

            print("Matching dishes:", len(dishes))
            print("PASSED")

            print("\nTEST 4: Quantity-aware budget")

            result = await call_tool(
                session,
                "recommend_food",
                {
                    "quantity": 2,
                    "budget": 300,
                    "limit": 10
                }
            )

            dishes = result["recommendations"]

            for dish in dishes:

                assert dish["quantity"] == 2
                assert dish["total_price"] <= 300

                assert (
                    dish["total_price"]
                    == dish["price"] * 2
                )

            print("Matching dishes:", len(dishes))
            print("PASSED")

            print("\nTEST 5: Impossible budget")

            result = await call_tool(
                session,
                "recommend_food",
                {
                    "budget": 1
                }
            )

            assert result["returned_dishes"] == 0
            assert result["recommendations"] == []

            print("PASSED")

            print("\nTEST 6: Recommendations do not modify cart")

            cart = await call_tool(
                session,
                "view_cart"
            )

            assert cart["total_items"] == 0

            print("PASSED")

            print(
                "\nAll 6 MCP recommendation tests passed."
            )


if __name__ == "__main__":
    asyncio.run(main())