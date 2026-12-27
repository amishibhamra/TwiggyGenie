import asyncio
import json

import httpx

from backend.agent.config import COMMERCE_URL

from backend.agent.mcp_client import (
    AgentMCPClient,
    MCPToolError,
    ALLOWED_TOOLS
)


async def create_test_user():

    async with httpx.AsyncClient(
        timeout=15
    ) as client:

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

        return response.json()["token"]


async def main():

    print("=" * 60)
    print("TWIGGY GENIE - AGENT MCP CLIENT TEST")
    print("=" * 60)

    token = await create_test_user()

    print("\nTest user created successfully.")

    client = AgentMCPClient(token)

    print("\nTEST 1: Tool discovery")

    tools = await client.list_tools()

    names = {tool["name"] for tool in tools}

    for name in sorted(names):
        print("-", name)

    assert names == ALLOWED_TOOLS

    print("TEST 1 PASSED")

    print("\nTEST 2: Authenticated health check")

    health = await client.call_tool(
        "health_check"
    )

    print(json.dumps(health, indent=2))

    assert health["success"]
    assert health["data"]["authenticated"]

    print("TEST 2 PASSED")

    print("\nTEST 3: Food recommendations")

    result = await client.call_tool(
        "recommend_food",
        {
            "budget": 300,
            "spice": "spicy",
            "strict_spice": True,
            "allergens": ["peanut"],
            "max_delivery_minutes": 30,
            "limit": 5
        }
    )

    recommendations = result["data"][
        "recommendations"
    ]

    print(
        json.dumps(
            recommendations,
            indent=2
        )
    )

    assert recommendations, (
        "No eligible dishes returned."
    )

    for dish in recommendations:

        assert dish["veg_type"] == "veg"

        assert "peanut" not in dish["allergens"]

        assert dish["total_price"] <= 300

        assert dish["delivery"] is not None

        assert (
            dish["delivery"]["delivery_minutes"]
            <= 30
        )

    print("TEST 3 PASSED")

    print("\nTEST 4: Add recommended food to cart")

    selected = recommendations[0]

    cart = await client.call_tool(
        "add_to_cart",
        {
            "dish_id": selected["dish_id"],
            "quantity": 1
        }
    )

    print(json.dumps(cart, indent=2))

    assert cart["data"]["total_items"] == 1

    assert cart["data"]["subtotal"] <= 300

    print("TEST 4 PASSED")

    print("\nTEST 5: View cart")

    cart = await client.call_tool(
        "view_cart"
    )

    assert cart["data"]["total_items"] == 1

    assert (
        cart["data"]["items"][0]["dish_id"]
        == selected["dish_id"]
    )

    print("TEST 5 PASSED")

    print("\nTEST 6: Preview order")

    preview = await client.call_tool(
        "preview_order",
        {"budget": 300}
    )

    print(json.dumps(preview, indent=2))

    assert preview["data"]["confirmation_id"]

    assert preview["data"]["requires_confirmation"]

    assert preview["data"]["total"] <= 300

    print("TEST 6 PASSED")

    print("\nTEST 7: Reject unapproved order")

    try:

        await client.call_tool(
            "place_order",
            {
                "confirmation_id": preview[
                    "data"
                ]["confirmation_id"],
                "confirmed": False
            }
        )

    except MCPToolError:

        print("Unapproved order rejected.")

    else:

        raise AssertionError(
            "Unapproved order was accepted."
        )

    print("TEST 7 PASSED")

    print("\nTEST 8: Reject unknown tool")

    try:

        await client.call_tool(
            "execute_arbitrary_code",
            {}
        )

    except MCPToolError:

        print("Unknown tool rejected.")

    else:

        raise AssertionError(
            "Unknown tool was accepted."
        )

    print("TEST 8 PASSED")

    print("\nTEST 9: Verify user isolation")

    second_token = await create_test_user()

    second_client = AgentMCPClient(
        second_token
    )

    second_cart = await second_client.call_tool(
        "view_cart"
    )

    assert second_cart["data"]["total_items"] == 0

    first_cart = await client.call_tool(
        "view_cart"
    )

    assert first_cart["data"]["total_items"] == 1

    print("TEST 9 PASSED")

    print("\nTEST 10: Clear test cart")

    cleared = await client.call_tool(
        "clear_cart"
    )

    assert cleared["data"]["total_items"] == 0

    print("TEST 10 PASSED")

    print("\n" + "=" * 60)
    print("ALL 10 AGENT MCP CLIENT TESTS PASSED")
    print("External LLM API calls: 0")
    print("=" * 60)


if __name__ == "__main__":

    asyncio.run(main())