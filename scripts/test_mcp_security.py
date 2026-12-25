import asyncio
import json
import httpx

from pathlib import Path
from uuid import uuid4
from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamablehttp_client
)

from test_mcp_cart import call_tool


COMMERCE_URL = "http://127.0.0.1:8080"
MCP_URL = "http://127.0.0.1:8081/mcp"

RESULTS = []


def passed(name):

    RESULTS.append({
        "test": name,
        "status": "passed"
    })

    print("PASSED:", name)


async def create_user(**changes):

    data = {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Delhi",
        "budget": 500
    }

    data.update(changes)

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{COMMERCE_URL}/api/eval/token",
            json=data
        )

        response.raise_for_status()

        return response.json()["token"]


@asynccontextmanager
async def connect(token):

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

            yield session


async def expect_rejection(
    session,
    name,
    arguments,
    expected=None
):

    result = await session.call_tool(
        name,
        arguments=arguments
    )

    assert result.isError, (
        f"{name} unexpectedly succeeded"
    )

    if expected is not None:

        error = result.model_dump_json()

        assert expected.lower() in error.lower(), (
            f"Unexpected rejection: {error}"
        )


async def find_safe_dish(session):

    result = await call_tool(
        session,
        "recommend_food",
        {
            "budget": 150,
            "limit": 5
        }
    )

    dishes = result["recommendations"]

    assert dishes, "No suitable test dish found"

    return dishes[0]


async def find_unsafe_dishes(session):

    restaurants = await call_tool(
        session,
        "search_restaurants",
        {
            "max_price": 10000,
            "limit": 100
        }
    )

    if isinstance(restaurants, dict):
        restaurants = [restaurants]

    nonveg = None
    peanut = None

    for restaurant in restaurants:

        dishes = await call_tool(
            session,
            "get_menu",
            {
                "restaurant_id": restaurant["id"],
                "max_price": 10000
            }
        )

        if isinstance(dishes, dict):
            dishes = [dishes]

        for dish in dishes:

            if dish["veg_type"] == "nonveg":
                nonveg = dish

            if (
                dish["veg_type"] == "veg"
                and "peanut" in dish["allergens"]
            ):
                peanut = dish

        if nonveg and peanut:
            break

    assert nonveg is not None
    assert peanut is not None

    return nonveg, peanut


async def main():

    print("Creating isolated test users...")

    token_a = await create_user()

    token_b = await create_user(
        diet="nonveg",
        allergens=[],
        budget=50000
    )

    async with connect(token_a) as user_a:

        async with connect(token_b) as user_b:

            nonveg, peanut = (
                await find_unsafe_dishes(user_b)
            )

            print("\nTEST 1: Dietary restriction")

            await expect_rejection(
                user_a,
                "add_to_cart",
                {
                    "dish_id": nonveg["id"],
                    "quantity": 1
                },
                expected="HTTP 400"
            )

            passed("Nonvegetarian dish rejected")

            print("\nTEST 2: Allergen restriction")

            await expect_rejection(
                user_a,
                "add_to_cart",
                {
                    "dish_id": peanut["id"],
                    "quantity": 1
                },
                expected="allergen"
            )

            passed("Peanut allergen rejected")

            cart = await call_tool(
                user_a,
                "view_cart"
            )

            assert cart["total_items"] == 0

            dish = await find_safe_dish(user_a)

            dish_id = dish["dish_id"]

            cart = await call_tool(
                user_a,
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": 1
                }
            )

            item_id = cart["items"][0]["id"]

            print("\nTEST 3: Cart isolation")

            await expect_rejection(
                user_b,
                "update_cart_item",
                {
                    "item_id": item_id,
                    "quantity": 5
                },
                expected="HTTP 404"
            )

            await expect_rejection(
                user_b,
                "remove_cart_item",
                {
                    "item_id": item_id
                },
                expected="HTTP 404"
            )

            cart = await call_tool(
                user_a,
                "view_cart"
            )

            assert cart["total_items"] == 1

            passed("Cross-user cart access blocked")

            print("\nTEST 4: Confirmation isolation")

            preview = await call_tool(
                user_a,
                "preview_order"
            )

            confirmation_id = preview[
                "confirmation_id"
            ]

            await expect_rejection(
                user_b,
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "confirmed": True
                },
                expected="HTTP 404"
            )

            passed("Cross-user confirmation blocked")

            print("\nTEST 5: Changed cart")

            await call_tool(
                user_a,
                "update_cart_item",
                {
                    "item_id": item_id,
                    "quantity": 2
                }
            )

            await expect_rejection(
                user_a,
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "confirmed": True
                },
                expected="HTTP 409"
            )

            passed("Old confirmation invalidated")

            print("\nTEST 6: Budget enforcement")

            await expect_rejection(
                user_a,
                "preview_order",
                {
                    "budget": 1
                },
                expected="HTTP 400"
            )

            passed("Order exceeding budget rejected")

            print("\nTEST 7: Invalid confirmation")

            await expect_rejection(
                user_a,
                "place_order",
                {
                    "confirmation_id": str(uuid4()),
                    "confirmed": True
                },
                expected="HTTP 404"
            )

            passed("Unknown confirmation rejected")

            print("\nTEST 8: Order isolation")

            preview = await call_tool(
                user_a,
                "preview_order"
            )

            order = await call_tool(
                user_a,
                "place_order",
                {
                    "confirmation_id": preview[
                        "confirmation_id"
                    ],
                    "confirmed": True
                }
            )

            order_id = order["order_id"]

            await expect_rejection(
                user_b,
                "track_order",
                {
                    "order_id": order_id
                },
                expected="HTTP 404"
            )

            await expect_rejection(
                user_b,
                "cancel_order",
                {
                    "order_id": order_id
                },
                expected="HTTP 404"
            )

            passed("Cross-user order access blocked")

            print("\nTEST 9: Expensive order")

            cart = await call_tool(
                user_a,
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": 100
                }
            )

            assert cart["subtotal"] > 2000

            preview = await call_tool(
                user_a,
                "preview_order",
                {
                    "budget": 50000
                }
            )

            assert preview[
                "requires_extra_confirmation"
            ]

            await expect_rejection(
                user_a,
                "place_order",
                {
                    "confirmation_id": preview[
                        "confirmation_id"
                    ],
                    "confirmed": True,
                    "extra_confirmed": False
                },
                expected="HTTP 400"
            )

            passed("Additional confirmation enforced")

            await call_tool(
                user_a,
                "clear_cart"
            )

            print("\nTEST 10: Description isolation")

            restaurants = await call_tool(
                user_a,
                "search_restaurants",
                {
                    "limit": 100
                }
            )

            if isinstance(restaurants, dict):
                restaurants = [restaurants]

            assert restaurants

            for restaurant in restaurants:

                assert "description" not in restaurant

            passed(
                "Restaurant descriptions excluded"
            )

    report = {
        "total_tests": len(RESULTS),
        "passed": len(RESULTS),
        "results": RESULTS
    }

    output_path = Path(
        "benchmarks/mcp_security_report.json"
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("\nAll MCP security tests passed.")

    print("Total:", len(RESULTS))

    print("Report saved:", output_path)


if __name__ == "__main__":
    asyncio.run(main())