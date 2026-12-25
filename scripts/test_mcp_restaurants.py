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
            data = data["result"]

        return data if isinstance(data, list) else [data]

    values = []

    for item in result.content:
        if item.type == "text":
            data = json.loads(item.text)

            if isinstance(data, list):
                values.extend(data)
            else:
                values.append(data)

    return values


async def main():

    print("Generating evaluation token...")

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{COMMERCE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Delhi",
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

            print("\nTEST 1: Search restaurants")

            result = await session.call_tool(
                "search_restaurants",
                arguments={
                    "max_price": 300,
                    "limit": 5
                }
            )

            restaurants = extract_result(result)

            assert len(restaurants) > 0

            for restaurant in restaurants:

                assert restaurant["city"].lower() == "delhi"
                assert restaurant["is_open"] is True

                print(
                    restaurant["id"],
                    restaurant["name"]
                )

            print("Restaurant search passed.")

            restaurant_id = restaurants[0]["id"]

            print("\nTEST 2: Retrieve safe menu")

            result = await session.call_tool(
                "get_menu",
                arguments={
                    "restaurant_id": restaurant_id,
                    "max_price": 300
                }
            )

            dishes = extract_result(result)

            assert len(dishes) > 0

            for dish in dishes:

                assert dish["veg_type"] == "veg"
                assert "peanut" not in dish["allergens"]
                assert dish["price"] <= 300

                print(
                    dish["id"],
                    dish["name"],
                    dish["price"]
                )

            print("Menu safety test passed.")

            print("\nAll MCP restaurant tests passed.")


if __name__ == "__main__":
    asyncio.run(main())