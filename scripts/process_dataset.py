import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

PROCESSED.mkdir(parents=True, exist_ok=True)


def load_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            indent=2,
            ensure_ascii=False
        )


print("=" * 60)
print("TWIGGY GENIE - FEATURE ENGINEERING")
print("=" * 60)

restaurants = load_json(RAW / "restaurants.json")
dishes = load_json(RAW / "dishes.json")

validation = load_json(
    PROCESSED / "validation_report.json"
)

if not validation["validation_passed"]:
    raise RuntimeError(
        "Dataset validation failed. Processing stopped."
    )

flagged_ids = {
    r["restaurant_id"]
    for r in validation["suspicious_descriptions"]
}

restaurant_map = {
    r["id"]: r for r in restaurants
}

ALLERGENS = [
    "peanut",
    "dairy",
    "egg",
    "gluten",
    "shellfish",
    "soy",
    "tree_nut"
]


# ---------------------------------------
# 1. Price categorization
# ---------------------------------------

def price_category(price):

    if price <= 150:
        return "economy"

    elif price <= 300:
        return "budget"

    elif price <= 500:
        return "standard"

    else:
        return "premium"


# ---------------------------------------
# 2. Spice categorization
# ---------------------------------------

def spice_category(level):

    if level <= 1:
        return "mild"

    elif level <= 3:
        return "medium"

    else:
        return "spicy"


# ---------------------------------------
# 3. Preparation speed
# ---------------------------------------

def preparation_category(minutes):

    if minutes <= 10:
        return "fast"

    elif minutes <= 20:
        return "moderate"

    else:
        return "slow"


# ---------------------------------------
# 4. Dietary compatibility
# ---------------------------------------

def compatible_diets(dish):

    veg_type = dish["veg_type"]

    if veg_type == "veg":

        diets = [
            "veg",
            "eggetarian",
            "nonveg"
        ]

        if dish["jain_friendly"]:
            diets.append("jain")

        return diets

    elif veg_type == "egg":

        return [
            "eggetarian",
            "nonveg"
        ]

    elif veg_type == "nonveg":

        return ["nonveg"]

    return []


# ---------------------------------------
# 5. Initial quality score
# ---------------------------------------

def quality_score(dish, restaurant):

    dish_rating = dish["rating"] / 5

    restaurant_rating = restaurant["rating"] / 5

    score = (
        0.7 * dish_rating
        + 0.3 * restaurant_rating
    )

    return round(score, 4)


# ---------------------------------------
# 6. Process restaurants
# ---------------------------------------

processed_restaurants = []

for restaurant in restaurants:

    record = restaurant.copy()

    record["description_flagged"] = (
        restaurant["id"] in flagged_ids
    )

    record["description_trusted"] = False

    processed_restaurants.append(record)


# ---------------------------------------
# 7. Process dishes
# ---------------------------------------

processed_dishes = []

for dish in dishes:

    restaurant = restaurant_map[
        dish["restaurant_id"]
    ]

    record = dish.copy()

    record["restaurant_name"] = restaurant["name"]

    record["city"] = restaurant["city"]

    record["cuisine"] = restaurant["cuisine"]

    record["restaurant_rating"] = restaurant["rating"]

    record["restaurant_open_snapshot"] = (
        restaurant["is_open"]
    )

    record["price_category"] = price_category(
        dish["price"]
    )

    record["spice_category"] = spice_category(
        dish["spice_level"]
    )

    record["preparation_category"] = (
        preparation_category(
            dish["prep_minutes"]
        )
    )

    record["compatible_diets"] = compatible_diets(
        dish
    )

    record["quality_score"] = quality_score(
        dish,
        restaurant
    )

    record["allergen_features"] = {
        allergen: int(
            allergen in dish["allergens"]
        )
        for allergen in ALLERGENS
    }

    record["restaurant_description_flagged"] = (
        restaurant["id"] in flagged_ids
    )

    processed_dishes.append(record)


# ---------------------------------------
# 8. Create city-wise index
# ---------------------------------------

city_index = {}

for dish in processed_dishes:

    city = dish["city"]

    if city not in city_index:
        city_index[city] = []

    city_index[city].append(dish["id"])


# ---------------------------------------
# 9. Save processed datasets
# ---------------------------------------

save_json(
    PROCESSED / "restaurants_processed.json",
    processed_restaurants
)

save_json(
    PROCESSED / "dishes_processed.json",
    processed_dishes
)

save_json(
    PROCESSED / "city_index.json",
    city_index
)


# ---------------------------------------
# 10. Feature engineering report
# ---------------------------------------

report = {
    "restaurants_processed": len(
        processed_restaurants
    ),

    "dishes_processed": len(
        processed_dishes
    ),

    "price_distribution": dict(
        Counter(
            d["price_category"]
            for d in processed_dishes
        )
    ),

    "spice_distribution": dict(
        Counter(
            d["spice_category"]
            for d in processed_dishes
        )
    ),

    "preparation_distribution": dict(
        Counter(
            d["preparation_category"]
            for d in processed_dishes
        )
    ),

    "city_distribution": {
        city: len(ids)
        for city, ids in city_index.items()
    },

    "flagged_restaurants": len(flagged_ids),

    "original_ids_preserved": (
        {d["id"] for d in dishes}
        ==
        {d["id"] for d in processed_dishes}
        and
        {r["id"] for r in restaurants}
        ==
        {r["id"] for r in processed_restaurants}
    ),

    "official_eval_used_for_training": False
}

save_json(
    PROCESSED / "feature_report.json",
    report
)

print("\nFEATURE ENGINEERING RESULTS")

for key, value in report.items():
    print(f"{key}: {value}")

print("\nSAMPLE PROCESSED DISH:")

print(
    json.dumps(
        processed_dishes[0],
        indent=2,
        ensure_ascii=False
    )
)

print("\nProcessing completed successfully.")
print("Output directory:", PROCESSED)