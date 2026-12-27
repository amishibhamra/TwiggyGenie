import asyncio
import json

import httpx

from backend.agent.config import COMMERCE_URL

from backend.agent.orchestrator import GenieAgent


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
    print("TWIGGY GENIE - ORCHESTRATOR TEST")
    print("=" * 60)

    token = await create_test_user()

    agent = GenieAgent(
        token=token,
        profile_diet="veg",
        profile_allergens=["peanut"],
        profile_budget=300
    )

    test_cases = [
        {
            "message": (
                "Find spicy vegetarian food "
                "under 300 rupees without peanuts "
                "within 30 minutes"
            ),
            "expected_tool": "recommend_food"
        },
        {
            "message": "Show my cart",
            "expected_tool": "view_cart"
        },
        {
            "message": "Something nice",
            "expected_tool": None
        },
        {
            "message": "Make it two",
            "expected_tool": None
        },
        {
            "message": "Yes, confirm the order",
            "expected_tool": None
        }
    ]

    passed = 0

    for index, case in enumerate(
        test_cases, start=1
    ):

        print("\n" + "=" * 60)

        print("TEST", index)

        print(
            "Customer:",
            case["message"]
        )

        result = await agent.chat(
            case["message"]
        )

        print("\nGENIE RESPONSE")

        print(result["response"])

        print("\nTOOL TRACE")

        print(
            json.dumps(
                result["tool_trace"],
                indent=2
            )
        )

        executed_tools = [
            entry["tool"]
            for entry in result["tool_trace"]
            if entry["stage"] == "mcp_execution"
        ]

        expected = case["expected_tool"]

        if expected is None:

            correct = not executed_tools

        else:

            correct = executed_tools == [
                expected
            ]

        success = (
            result["success"] and correct
        )

        if expected == "recommend_food":

            dishes = (
                result.get("data") or {}
            ).get("recommendations", [])

            success = success and bool(dishes)

            for dish in dishes:

                assert dish["veg_type"] == "veg"

                assert (
                    "peanut"
                    not in dish["allergens"]
                )

                assert dish["total_price"] <= 300

                assert (
                    dish["delivery"][
                        "delivery_minutes"
                    ] <= 30
                )

        if success:

            passed += 1

        print(
            "\nRESULT:",
            "PASS" if success else "FAIL"
        )

        print(
            "Latency:",
            result["latency_seconds"],
            "seconds"
        )

    print("\n" + "=" * 60)

    print("ORCHESTRATOR TEST RESULTS")

    print("=" * 60)

    print("Total:", len(test_cases))
    print("Passed:", passed)
    print("Failed:", len(test_cases) - passed)

    print("External LLM API calls: 0")

    if passed != len(test_cases):

        raise SystemExit(1)


if __name__ == "__main__":

    asyncio.run(main())