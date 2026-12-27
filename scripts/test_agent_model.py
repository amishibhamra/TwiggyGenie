import json

from backend.agent.local_model import (
    get_local_model
)


PREFERENCE_SCHEMA = {
    "type": "object",
    "properties": {
        "diet": {
            "type": "string",
            "enum": ["veg", "vegetarian"]
        },
        "budget": {
            "type": "integer",
            "minimum": 1
        },
        "spice": {
            "type": "string",
            "enum": [
                "mild",
                "medium",
                "spicy"
            ]
        },
        "allergens": {
            "type": "array",
            "items": {
                "type": "string"
            }
        }
    },
    "required": [
        "diet",
        "budget",
        "spice",
        "allergens"
    ],
    "additionalProperties": False
}


def main():

    print("=" * 60)
    print("TWIGGY GENIE - LOCAL AGENT TEST")
    print("=" * 60)

    model = get_local_model()

    print("\nMODEL INFORMATION")

    print(
        json.dumps(
            model.get_model_info(),
            indent=2
        )
    )

    print("\nTEST 1: Natural language")

    result = model.generate(
        messages=[
            {
                "role": "system",
                "content": (
                    "You are Twiggy Genie, "
                    "a food ordering assistant. "
                    "Keep answers short. "
                    "Never invent menu availability."
                )
            },
            {
                "role": "user",
                "content": (
                    "What does vegetarian food mean?"
                    "\n/no_think"
                )
            }
        ]
    )

    print(json.dumps(result, indent=2))

    assert result["content"]
    assert "<think>" not in result["content"]
    assert result["external_api_calls"] == 0

    print("TEST 1 PASSED")

    print("\nTEST 2: Structured JSON extraction")

    result = model.generate(
        messages=[
            {
                "role": "system",
                "content": (
                    "Extract food preferences. "
                    "Return only a JSON object. "
                    "Budget must be an integer in rupees. "
                    "Under 300 means budget: 300. "
                    "Extract diet, budget, spice "
                    "and allergens."
                )
            },
            {
                "role": "user",
                "content": (
                    "I want spicy vegetarian food "
                    "under 300 rupees without peanuts."
                    "\n/no_think"
                )
            }
        ],
        json_mode=True,
        json_schema=PREFERENCE_SCHEMA,
        temperature=0.0,
        max_tokens=256
    )

    print(json.dumps(result, indent=2))

    assert result["finish_reason"] != "length"

    extracted = json.loads(
        result["content"]
    )

    print("\nEXTRACTED PREFERENCES")

    print(
        json.dumps(
            extracted,
            indent=2
        )
    )

    assert isinstance(extracted, dict)

    assert type(extracted.get("budget")) is int

    assert extracted["budget"] == 300

    assert extracted.get("spice") == "spicy"

    assert extracted.get("diet") in (
        "veg", "vegetarian"
    )

    allergens = extracted.get("allergens", [])

    assert isinstance(allergens, list)

    assert any(
        str(item).lower() in (
            "peanut", "peanuts"
        )
        for item in allergens
    )

    print("TEST 2 PASSED")

    print("\nTEST 3: Model reuse")

    second_reference = get_local_model()

    assert model is second_reference

    print("Model caching verified.")

    print("TEST 3 PASSED")

    print("\n" + "=" * 60)
    print("ALL LOCAL AGENT TESTS PASSED")
    print("External LLM API calls: 0")
    print("=" * 60)


if __name__ == "__main__":
    main()