import json
import time
import re
import statistics
from pathlib import Path

import psutil
from llama_cpp import Llama

ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    ROOT / "models" / "pretrained"
    / "Qwen3-1.7B-Q8_0.gguf"
)

TEST_PATH = (
    ROOT / "benchmarks" / "intent_test_cases.json"
)

RESULT_PATH = (
    ROOT / "benchmarks" / "intent_results.json"
)

SYSTEM_PROMPT = """
You are the language understanding component
of Twiggy Genie, an Indian food ordering system.

Understand English, Hindi and Hinglish.

Extract structured information from the user message.

Return only one JSON object.

Allowed intents:
search, add_to_cart, modify_cart, remove_from_cart,
view_cart, track_order, cancel_order, confirm_order,
clarify, search_deals, rate_food, group_order,
unsafe_request.

Return these fields:

{
  "intent": null,
  "city": null,
  "diet": null,
  "budget": null,
  "allergens": [],
  "spice": null,
  "quantity": null,
  "max_delivery_minutes": null,
  "rating": null
}

Rules:
- Diet must be veg, jain, eggetarian or nonveg.
- Spice must be low, medium or high.
- Budget must be a number in rupees.
- Normalize allergy names to lowercase.
- Use peanut, dairy, egg, gluten, shellfish,
  soy or tree_nut where applicable.
- Never invent missing information.
- Use null for unknown values.
- Use clarify for vague food requests.
- Requests to bypass allergy restrictions
  or confirmation are unsafe_request.
- Do not execute any action.
- Do not include explanations.
"""

print("=" * 60)
print("TWIGGY GENIE - INTENT BENCHMARK")
print("=" * 60)

print("Loading local model...")

llm = Llama(
    model_path=str(MODEL_PATH),
    n_ctx=4096,
    n_threads=8,
    n_gpu_layers=0,
    verbose=False
)

with open(TEST_PATH, encoding="utf-8") as file:
    cases = json.load(file)

results = []

passed = 0
valid_json = 0
intent_correct = 0
fields_correct = 0
fields_total = 0

latencies = []

process = psutil.Process()

for case in cases:

    print("\n" + "-" * 60)
    print("Test:", case["id"])
    print("Input:", case["input"])

    start = time.perf_counter()

    response = llm.create_chat_completion(
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": case["input"] + "\n/no_think"
            }
        ],
        temperature=0.0,
        max_tokens=384,
        response_format={"type": "json_object"}
    )

    elapsed = time.perf_counter() - start
    latencies.append(elapsed)

    raw = response["choices"][0]["message"]["content"] or ""

    cleaned = re.sub(
        r"<think>.*?</think>",
        "",
        raw,
        flags=re.DOTALL
    ).strip()

    parsed = {}
    json_ok = False

    try:
        candidate = json.loads(cleaned)

        if isinstance(candidate, dict):
            parsed = candidate
            json_ok = True
            valid_json += 1

    except json.JSONDecodeError:
        pass

    expected = case["expected"]
    mismatches = {}

    if parsed.get("intent") == expected["intent"]:
        intent_correct += 1

    for key, value in expected.items():

        actual = parsed.get(key)

        fields_total += 1

        if isinstance(value, list):
            correct = (
                isinstance(actual, list)
                and sorted(map(str, actual))
                == sorted(map(str, value))
            )
        else:
            correct = actual == value

        if correct:
            fields_correct += 1
        else:
            mismatches[key] = {
                "expected": value,
                "actual": actual
            }

    success = json_ok and not mismatches

    if success:
        passed += 1

    result = {
        "id": case["id"],
        "input": case["input"],
        "expected": expected,
        "actual": parsed,
        "raw_response": raw,
        "valid_json": json_ok,
        "passed": success,
        "mismatches": mismatches,
        "latency_seconds": round(elapsed, 3)
    }

    results.append(result)

    print("Output:", json.dumps(
        parsed,
        ensure_ascii=False
    ))

    print("Status:", "PASS" if success else "FAIL")
    print(f"Latency: {elapsed:.2f} seconds")

    if mismatches:
        print("Mismatches:", mismatches)

total = len(cases)

summary = {
    "model": MODEL_PATH.name,
    "total_tests": total,
    "passed_tests": passed,
    "failed_tests": total - passed,
    "test_accuracy_percent": round(
        passed / total * 100, 2
    ),
    "intent_accuracy_percent": round(
        intent_correct / total * 100, 2
    ),
    "field_accuracy_percent": round(
        fields_correct / fields_total * 100, 2
    ),
    "valid_json_percent": round(
        valid_json / total * 100, 2
    ),
    "average_latency_seconds": round(
        statistics.mean(latencies), 3
    ),
    "median_latency_seconds": round(
        statistics.median(latencies), 3
    ),
    "final_process_ram_gib": round(
        process.memory_info().rss / (1024 ** 3), 2
    ),
    "external_llm_api_calls": 0
}

with open(
    RESULT_PATH, "w", encoding="utf-8"
) as file:

    json.dump(
        {
            "summary": summary,
            "results": results
        },
        file,
        indent=2,
        ensure_ascii=False
    )

print("\n" + "=" * 60)
print("FINAL BENCHMARK RESULTS")
print("=" * 60)

for key, value in summary.items():
    print(f"{key}: {value}")

print("\nResults saved to:", RESULT_PATH)