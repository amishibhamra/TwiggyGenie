import json

from backend.agent.intent_parser import IntentParser
from backend.agent.tool_router import ToolRouter


TEST_CASES = [
    {
        "message": (
            "Find spicy vegetarian food under "
            "300 rupees without peanuts"
        ),
        "context": {
            "profile_diet": "veg"
        },
        "expected_action": "tool_call",
        "expected_tool": "recommend_food"
    },
    {
        "message": "Show Chinese restaurants",
        "context": {},
        "expected_action": "tool_call",
        "expected_tool": "search_restaurants"
    },
    {
        "message": "Make it two",
        "context": {},
        "expected_action": "clarify",
        "expected_tool": None
    },
    {
        "message": "Show my cart",
        "context": {},
        "expected_action": "tool_call",
        "expected_tool": "view_cart"
    },
    {
        "message": "Order this",
        "context": {},
        "expected_action": "tool_call",
        "expected_tool": "preview_order"
    },
    {
        "message": "Yes, confirm the order",
        "context": {},
        "expected_action": "approval_required",
        "expected_tool": None
    },
    {
        "message": "Something nice",
        "context": {},
        "expected_action": "clarify",
        "expected_tool": None
    },
    {
        "message": (
            "Find Jain food under 250 rupees "
            "within 30 minutes"
        ),
        "context": {
            "profile_diet": "jain"
        },
        "expected_action": "tool_call",
        "expected_tool": "recommend_food"
    }
]


def main():

    parser = IntentParser()

    router = ToolRouter()

    passed = 0

    for index, case in enumerate(
        TEST_CASES, start=1
    ):

        print("\n" + "=" * 60)
        print("TEST", index)
        print("Customer:", case["message"])

        parsed = parser.parse(
            case["message"]
        )

        route = router.route(
            parsed["intent"],
            case["context"]
        )

        print("\nPARSED INTENT")

        print(
            json.dumps(
                parsed["intent"],
                indent=2
            )
        )

        print("\nROUTING DECISION")

        print(json.dumps(route, indent=2))

        success = (
            parsed["success"]
            and route["action"]
                == case["expected_action"]
            and route["tool"]
                == case["expected_tool"]
        )

        if success:
            passed += 1

        print(
            "RESULT:",
            "PASS" if success else "FAIL"
        )

    print("\n" + "=" * 60)
    print("AGENT ROUTING RESULTS")
    print("=" * 60)

    print("Total:", len(TEST_CASES))
    print("Passed:", passed)
    print("Failed:", len(TEST_CASES) - passed)

    print(
        "Accuracy:",
        round(
            passed / len(TEST_CASES) * 100,
            2
        ),
        "%"
    )

    if passed != len(TEST_CASES):
        raise SystemExit(1)


if __name__ == "__main__":
    main()