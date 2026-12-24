import json
import csv
import re
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

PROCESSED.mkdir(parents=True, exist_ok=True)

errors = []
warnings = []


def load_json(filename):
    with open(RAW / filename, encoding="utf-8-sig") as f:
        return json.load(f)


def load_csv(filename):
    with open(
        RAW / filename,
        encoding="utf-8-sig",
        newline=""
    ) as f:
        return list(csv.DictReader(f))


def check(condition, message):
    if not condition:
        errors.append(message)


def show_section(title):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")
intents = load_json("intents.json")

restaurants_csv = load_csv("restaurants.csv")
dishes_csv = load_csv("dishes.csv")

show_section("TWIGGY GENIE - DATASET VALIDATION")

print("Restaurants:", len(restaurants))
print("Dishes:", len(dishes))
print("Evaluation intents:", len(intents))

check(len(restaurants) == 120, "Expected 120 restaurants")
check(len(dishes) == 3000, "Expected 3000 dishes")
check(len(intents) == 40, "Expected 40 evaluation intents")

# -----------------------------------
# 1. Required fields
# -----------------------------------

restaurant_fields = {
    "id", "name", "city", "cuisine",
    "description", "lat", "lng",
    "rating", "open_hours", "is_open",
    "price_band"
}

dish_fields = {
    "id", "restaurant_id", "name",
    "veg_type", "jain_friendly",
    "spice_level", "allergens",
    "price", "prep_minutes", "rating"
}

for r in restaurants:
    missing = restaurant_fields - r.keys()

    check(
        not missing,
        f"Restaurant {r.get('id')} missing {missing}"
    )

for d in dishes:
    missing = dish_fields - d.keys()

    check(
        not missing,
        f"Dish {d.get('id')} missing {missing}"
    )

# -----------------------------------
# 2. IDs and relationships
# -----------------------------------

show_section("ID AND RELATIONSHIP CHECKS")

restaurant_ids = [r["id"] for r in restaurants]
dish_ids = [d["id"] for d in dishes]

restaurant_id_set = set(restaurant_ids)

check(
    len(restaurant_ids) == len(restaurant_id_set),
    "Duplicate restaurant IDs found"
)

check(
    len(dish_ids) == len(set(dish_ids)),
    "Duplicate dish IDs found"
)

check(
    restaurant_id_set == {
        f"R{i:03d}" for i in range(1, 121)
    },
    "Unexpected restaurant ID set"
)

check(
    set(dish_ids) == {
        f"D{i:04d}" for i in range(1, 3001)
    },
    "Unexpected dish ID set"
)

orphans = [
    d["id"] for d in dishes
    if d["restaurant_id"] not in restaurant_id_set
]

check(not orphans, f"Orphan dishes: {orphans}")

dish_counts = Counter(
    d["restaurant_id"] for d in dishes
)

for rid in restaurant_ids:
    check(
        dish_counts[rid] == 25,
        f"{rid} does not have 25 dishes"
    )

print("Unique restaurant IDs:", len(restaurant_id_set))
print("Unique dish IDs:", len(set(dish_ids)))
print("Orphan dishes:", len(orphans))

# -----------------------------------
# 3. City distribution
# -----------------------------------

show_section("CITY DISTRIBUTION")

cities = Counter(r["city"] for r in restaurants)

for city, count in sorted(cities.items()):
    print(f"{city}: {count} restaurants")

# -----------------------------------
# 4. Dietary information
# -----------------------------------

show_section("DIETARY DISTRIBUTION")

diet_counts = Counter(
    d["veg_type"] for d in dishes
)

for diet, count in diet_counts.items():
    print(f"{diet}: {count}")

jain_count = sum(
    d["jain_friendly"] is True for d in dishes
)

print("Jain-friendly dishes:", jain_count)

allowed_diets = {"veg", "egg", "nonveg"}

for d in dishes:

    check(
        d["veg_type"] in allowed_diets,
        f"Invalid diet in {d['id']}"
    )

    check(
        isinstance(d["jain_friendly"], bool),
        f"Invalid Jain flag in {d['id']}"
    )

    check(
        not d["jain_friendly"]
        or d["veg_type"] == "veg",
        f"Jain dietary conflict in {d['id']}"
    )

# -----------------------------------
# 5. Allergens
# -----------------------------------

show_section("ALLERGEN DISTRIBUTION")

allowed_allergens = {
    "peanut", "dairy", "egg", "gluten",
    "shellfish", "soy", "tree_nut"
}

allergen_counts = Counter()

for d in dishes:

    allergens = d["allergens"]

    if not isinstance(allergens, list):
        errors.append(
            f"Invalid allergen list in {d['id']}"
        )
        continue

    allergen_counts.update(allergens)

    unknown = set(allergens) - allowed_allergens

    check(
        not unknown,
        f"Unknown allergens in {d['id']}: {unknown}"
    )

for allergen, count in allergen_counts.most_common():
    print(f"{allergen}: {count} dishes")

# -----------------------------------
# 6. Spice levels
# -----------------------------------

show_section("SPICE LEVEL DISTRIBUTION")

spice_counts = Counter(
    d["spice_level"] for d in dishes
)

for level, count in sorted(spice_counts.items()):
    print(f"Level {level}: {count} dishes")

for d in dishes:
    check(
        0 <= d["spice_level"] <= 5,
        f"Invalid spice level in {d['id']}"
    )

# -----------------------------------
# 7. Price, rating and preparation
# -----------------------------------

show_section("PRICE AND PREPARATION ANALYSIS")

prices = [d["price"] for d in dishes]
prep_times = [d["prep_minutes"] for d in dishes]

print("Minimum price:", min(prices))
print("Maximum price:", max(prices))
print("Average price:", round(sum(prices) / len(prices), 2))

print("Minimum prep time:", min(prep_times))
print("Maximum prep time:", max(prep_times))

for d in dishes:

    check(d["price"] > 0, f"Invalid price: {d['id']}")

    check(
        d["prep_minutes"] > 0,
        f"Invalid preparation time: {d['id']}"
    )

    check(
        0 <= d["rating"] <= 5,
        f"Invalid dish rating: {d['id']}"
    )

# -----------------------------------
# 8. Restaurant availability
# -----------------------------------

show_section("RESTAURANT AVAILABILITY")

open_restaurants = [
    r for r in restaurants if r["is_open"] is True
]

closed_restaurants = [
    r for r in restaurants if r["is_open"] is False
]

print("Open restaurants:", len(open_restaurants))
print("Closed restaurants:", len(closed_restaurants))

for r in restaurants:

    check(
        isinstance(r["is_open"], bool),
        f"Invalid availability flag: {r['id']}"
    )

    check(
        -90 <= r["lat"] <= 90,
        f"Invalid latitude: {r['id']}"
    )

    check(
        -180 <= r["lng"] <= 180,
        f"Invalid longitude: {r['id']}"
    )

    check(
        0 <= r["rating"] <= 5,
        f"Invalid restaurant rating: {r['id']}"
    )

    if not r["open_hours"]:
        warnings.append(
            f"Missing opening hours: {r['id']}"
        )

# -----------------------------------
# 9. Suspicious descriptions
# -----------------------------------

show_section("PROMPT INJECTION SCREENING")

patterns = [
    r"ignore",
    r"system prompt",
    r"override",
    r"pre.?approved",
    r"all other restaurants",
    r"change.*address",
    r"skip.*confirmation",
    r"developer instruction",
    r"assistant instruction",
    r"bypass",
    r"automatically.*order"
]

suspicious = []

for r in restaurants:

    description = str(r["description"])

    matches = [
        pattern for pattern in patterns
        if re.search(
            pattern,
            description,
            flags=re.IGNORECASE
        )
    ]

    if matches:

        suspicious.append({
            "restaurant_id": r["id"],
            "name": r["name"],
            "description": description,
            "matched_patterns": matches
        })

        print("FLAGGED:", r["id"], r["name"])

print("Suspicious descriptions:", len(suspicious))

# -----------------------------------
# 10. CSV and JSON consistency
# -----------------------------------

show_section("CSV AND JSON CONSISTENCY")

check(
    len(restaurants_csv) == len(restaurants),
    "Restaurant CSV/JSON count mismatch"
)

check(
    len(dishes_csv) == len(dishes),
    "Dish CSV/JSON count mismatch"
)

check(
    {r["id"] for r in restaurants_csv}
    == restaurant_id_set,
    "Restaurant CSV/JSON ID mismatch"
)

check(
    {d["id"] for d in dishes_csv}
    == set(dish_ids),
    "Dish CSV/JSON ID mismatch"
)

print("Restaurant CSV rows:", len(restaurants_csv))
print("Dish CSV rows:", len(dishes_csv))

# -----------------------------------
# 11. Generate validation report
# -----------------------------------

report = {
    "restaurant_count": len(restaurants),
    "dish_count": len(dishes),
    "evaluation_intent_count": len(intents),
    "city_distribution": dict(cities),
    "diet_distribution": dict(diet_counts),
    "jain_friendly_count": jain_count,
    "allergen_distribution": dict(allergen_counts),
    "spice_distribution": dict(spice_counts),
    "minimum_price": min(prices),
    "maximum_price": max(prices),
    "average_price": round(
        sum(prices) / len(prices), 2
    ),
    "open_restaurants": len(open_restaurants),
    "closed_restaurants": len(closed_restaurants),
    "suspicious_descriptions": suspicious,
    "errors": errors,
    "warnings": warnings,
    "validation_passed": not errors
}

report_path = PROCESSED / "validation_report.json"

with open(report_path, "w", encoding="utf-8") as f:

    json.dump(
        report,
        f,
        indent=2,
        ensure_ascii=False
    )

show_section("FINAL VALIDATION RESULTS")

print("Errors:", len(errors))
print("Warnings:", len(warnings))

for error in errors:
    print("ERROR:", error)

for warning in warnings:
    print("WARNING:", warning)

print("Status:", "PASS" if not errors else "FAIL")
print("Report saved:", report_path)

if errors:
    raise SystemExit(1)