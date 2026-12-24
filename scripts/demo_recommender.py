import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.engine.recommender import RecommendationEngine

engine = RecommendationEngine()

scenarios = [
    {
        "title": "Spicy vegetarian food without peanuts",
        "city": "Bengaluru",
        "diet": "veg",
        "budget": 300,
        "allergens": ["peanut"],
        "spice": "spicy",
        "strict_spice": True,
        "limit": 3
    },
    {
        "title": "Jain-friendly lunch",
        "city": "Mumbai",
        "diet": "jain",
        "budget": 400,
        "limit": 3
    },
    {
        "title": "Dairy-free vegetarian dinner",
        "city": "Delhi",
        "diet": "veg",
        "budget": 350,
        "allergens": ["dairy"],
        "limit": 3
    },
    {
        "title": "Non-vegetarian food without shellfish",
        "city": "Chennai",
        "diet": "nonveg",
        "budget": 500,
        "allergens": ["shellfish"],
        "limit": 3
    },
    {
        "title": "Two portions within total budget",
        "city": "Pune",
        "diet": "veg",
        "budget": 500,
        "quantity": 2,
        "limit": 3
    },
    {
        "title": "Impossible budget",
        "city": "Hyderabad",
        "diet": "veg",
        "budget": 10,
        "limit": 3
    }
]

report = []

print("=" * 65)
print("TWIGGY GENIE - RECOMMENDATION ENGINE DEMO")
print("=" * 65)

for index, scenario in enumerate(scenarios, start=1):

    params = scenario.copy()
    title = params.pop("title")

    print("\n" + "=" * 65)
    print(f"SCENARIO {index}: {title}")
    print("=" * 65)

    print("REQUEST:")
    print(json.dumps(params, indent=2))

    start = time.perf_counter()

    results = engine.recommend(**params)

    elapsed = round(
        (time.perf_counter() - start) * 1000, 3
    )

    print("\nRECOMMENDATIONS:")

    recommendations = results["recommendations"]
    result_count = len(recommendations)

    if not recommendations:
        print("No matching dishes found.")
        print("Constraints were not relaxed.")
    else:
        print(json.dumps(
            results,
            indent=2,
            ensure_ascii=False,
            default=str
        ))

    print(f"\nCandidates examined: {results['total_candidates']}")
    print(f"Eligible dishes: {results['eligible_dishes']}")
    print(f"Results found: {result_count}")
    print(f"Latency: {elapsed} ms")

    report.append({
        "scenario": title,
        "request": params,
        "results": results,
        "result_count": result_count,
        "latency_ms": elapsed
    })

output = ROOT / "benchmarks" / "recommendation_demo.json"

output.write_text(
    json.dumps(
        report,
        indent=2,
        ensure_ascii=False,
        default=str
    ),
    encoding="utf-8"
)

print("\n" + "=" * 65)
print("DEMONSTRATION COMPLETED")
print("=" * 65)
print(f"Scenarios executed: {len(report)}")
print("External LLM API calls: 0")
print(f"Report saved: {output}")