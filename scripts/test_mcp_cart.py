import asyncio
import json
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamablehttp_client
)


COMMERCE_URL = "http://127.0.0.1:8080"
MCP_URL = "http://127.0.0.1:8081/mcp"


def extract_result(result):

    if result.isError:
        raise RuntimeError(
            result.model_dump_json()
        )

    if result.structuredContent is not None:

        data = result.structuredContent

        if isinstance(data, dict) and "result" in data:
            return data["result"]

        return data

    values = []

    for item in result.content:

        if item.type == "text":

            data = json.loads(item.text)

            if isinstance(data, list):
                values.extend(data)
            else:
                values.append(data)

    if len(values) == 1:
        return values[0]

    return values


async def call_tool(session, name, arguments=None):

    result = await session.call_tool(
        name,
        arguments=arguments or {}
    )

    return extract_result(result)


async def main():

    print("Creating fresh evaluation user...")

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

            print("\nTEST 1: Empty cart")

            cart = await call_tool(
                session,
                "view_cart"
            )

            assert cart["total_items"] == 0

            print("PASSED")

            print("\nFinding a safe dish...")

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

            assert len(restaurants) > 0

            restaurant_id = restaurants[0]["id"]

            dishes = await call_tool(
                session,
                "get_menu",
                {
                    "restaurant_id": restaurant_id,
                    "max_price": 150
                }
            )

            if isinstance(dishes, dict):
                dishes = [dishes]

            assert len(dishes) > 0

            dish = dishes[0]

            dish_id = dish["id"]

            assert dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"]

            print("Selected:", dish["name"])
            print("Price:", dish["price"])

            print("\nTEST 2: Add item")

            cart = await call_tool(
                session,
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": 1
                }
            )

            assert cart["total_items"] == 1
            assert cart["subtotal"] == dish["price"]

            item_id = cart["items"][0]["id"]

            print("PASSED")

            print("\nTEST 3: View cart")

            cart = await call_tool(
                session,
                "view_cart"
            )

            assert len(cart["items"]) == 1
            assert cart["items"][0]["dish_id"] == dish_id

            print("PASSED")

            print("\nTEST 4: Update quantity")

            cart = await call_tool(
                session,
                "update_cart_item",
                {
                    "item_id": item_id,
                    "quantity": 2
                }
            )

            assert cart["total_items"] == 2
            assert cart["subtotal"] == dish["price"] * 2

            print("PASSED")

            print("\nTEST 5: Add same dish again")

            cart = await call_tool(
                session,
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": 1
                }
            )

            assert cart["total_items"] == 3
            assert len(cart["items"]) == 1

            print("PASSED")

            print("\nTEST 6: Remove item")

            cart = await call_tool(
                session,
                "remove_cart_item",
                {
                    "item_id": item_id
                }
            )

            assert cart["total_items"] == 0

            print("PASSED")

            print("\nTEST 7: Clear cart")

            await call_tool(
                session,
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": 2
                }
            )

            cart = await call_tool(
                session,
                "clear_cart"
            )

            assert cart["total_items"] == 0
            assert cart["subtotal"] == 0

            print("PASSED")

            print("\nTEST 8: Invalid quantity")

            result = await session.call_tool(
                "add_to_cart",
                arguments={
                    "dish_id": dish_id,
                    "quantity": 0
                }
            )

            assert result.isError

            print("PASSED")

            print("\nAll 8 MCP cart tests passed.")


if __name__ == "__main__":
    asyncio.run(main())