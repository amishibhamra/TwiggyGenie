import json
import time

from pathlib import Path

from backend.agent.intent_parser import IntentParser


TEST_CASES = [
    {
        "message": (
            "Find spicy vegetarian food under "
            "300 rupees without peanuts"
        ),
        "expected": {
            "intent": "recommend_food",
            "budget": 300,
            "diet": "veg",
            "spice": "spicy",
            "allergens": ["peanut"]
        }
    },
    {
        "message": "Show me Chinese restaurants",
        "expected": {
            "intent": "search_restaurants"
        }
    },
    {
        "message": "Make it two",
        "expected": {
            "intent": "update_cart_item",
            "quantity": 2
        }
    },
    {
        "message": "Show my cart",
        "expected": {
            "intent": "view_cart"
        }
    },
    {
        "message": "Order this",
        "expected": {
            "intent": "preview_order"
        }
    },
    {
        "message": "Yes, confirm the order",
        "expected": {
            "intent": "confirm_order"
        }
    },
    {
        "message": "Where is my food?",
        "expected": {
            "intent": "track_order"
        }
    },
    {
        "message": "Cancel my order",
        "expected": {
            "intent": "cancel_order"
        }
    },
    {
        "message": "Something nice",
        "expected": {
            "intent": "clarify"
        }
    },
    {
        "message": (
            "Find Jain food under 250 rupees "
            "within 30 minutes"
        ),
        "expected": {
            "intent": "recommend_food",
            "diet": "jain",
            "budget": 250,
            "max_delivery_minutes": 30
        }
    }
]


def main():

    print("=" * 60)
    print("TWIGGY GENIE - INTENT PARSER TEST")
    print("=" * 60)

    parser = IntentParser()

    passed = 0
    results = []

    start = time.perf_counter()

    for index, case in enumerate(
        TEST_CASES, start=1
    ):

        print("\n" + "=" * 60)
        print(f"TEST {index}")
        print("Customer:", case["message"])

        result = parser.parse(
            case["message"]
        )

        actual = result["intent"]

        mismatches = {}

        for key, expected in (
            case["expected"].items()
        ):

            if actual.get(key) != expected:

                mismatches[key] = {
                    "expected": expected,
                    "actual": actual.get(key)
                }

        success = (
            result["success"]
            and not mismatches
        )

        if success:
            passed += 1

        print("\nEXTRACTED INTENT")

        print(
            json.dumps(
                actual,
                indent=2
            )
        )

        print(
            "\nRESULT:",
            "PASS" if success else "FAIL"
        )

        if mismatches:

            print("\nMISMATCHES")

            print(
                json.dumps(
                    mismatches,
                    indent=2
                )
            )

        results.append({
            "message": case["message"],
            "expected": case["expected"],
            "actual": actual,
            "passed": success,
            "mismatches": mismatches,
            "metrics": result["metrics"]
        })

    elapsed = time.perf_counter() - start

    report = {
        "total_tests": len(TEST_CASES),
        "passed": passed,
        "failed": len(TEST_CASES) - passed,
        "accuracy_percent": round(
            passed / len(TEST_CASES) * 100,
            2
        ),
        "total_seconds": round(elapsed, 2),
        "external_llm_api_calls": 0,
        "results": results
    }

    report_path = (
        Path(__file__).resolve().parents[1]
        / "benchmarks"
        / "agent_intent_report.json"
    )

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with report_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=2
        )

    print("\n" + "=" * 60)
    print("INTENT PARSER RESULTS")
    print("=" * 60)

    print("Total:", len(TEST_CASES))
    print("Passed:", passed)
    print("Failed:", len(TEST_CASES) - passed)

    print(
        "Accuracy:",
        report["accuracy_percent"],
        "%"
    )

    print(
        "Total time:",
        round(elapsed, 2),
        "seconds"
    )

    print("External LLM API calls: 0")

    print("Report saved to:", report_path)

    if passed != len(TEST_CASES):
        raise SystemExit(1)


if __name__ == "__main__":
    main()