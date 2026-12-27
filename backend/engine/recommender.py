import json
import math
from pathlib import Path
from collections import Counter


ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data" / "processed"


VALID_DIETS = {
    "veg",
    "jain",
    "eggetarian",
    "nonveg"
}

VALID_ALLERGENS = {
    "peanut",
    "dairy",
    "egg",
    "gluten",
    "shellfish",
    "soy",
    "tree_nut"
}

SPICE_TARGETS = {
    "mild": 1,
    "medium": 3,
    "spicy": 5
}


def load_json(path):

    with open(path, encoding="utf-8") as f:
        return json.load(f)


class RecommendationEngine:

    def __init__(self):

        self.dishes = load_json(
            DATA / "dishes_processed.json"
        )

        self.restaurants = load_json(
            DATA / "restaurants_processed.json"
        )

        self.restaurant_map = {
            r["id"]: r
            for r in self.restaurants
        }

        self.dish_map = {
            d["id"]: d
            for d in self.dishes
        }

        self.city_index = {}

        for dish in self.dishes:

            city = dish["city"].casefold()

            self.city_index.setdefault(
                city, []
            ).append(dish)

    # ----------------------------------
    # Distance calculation
    # ----------------------------------

    @staticmethod
    def calculate_distance(
        lat1, lon1, lat2, lon2
    ):

        radius = 6371

        lat1 = math.radians(lat1)
        lat2 = math.radians(lat2)

        dlat = lat2 - lat1

        dlon = math.radians(
            lon2 - lon1
        )

        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1)
            * math.cos(lat2)
            * math.sin(dlon / 2) ** 2
        )

        a = max(0, min(1, a))

        return radius * 2 * math.asin(
            math.sqrt(a)
        )

    # ----------------------------------
    # Estimated delivery time
    # ----------------------------------

    def estimate_delivery(
        self,
        dish,
        user_lat,
        user_lng
    ):

        restaurant = self.restaurant_map[
            dish["restaurant_id"]
        ]

        distance = self.calculate_distance(
            user_lat,
            user_lng,
            restaurant["lat"],
            restaurant["lng"]
        )

        # Assumed average travel speed
        speed_kmph = 20

        travel_minutes = (
            distance / speed_kmph
        ) * 60

        delivery_minutes = math.ceil(
            dish["prep_minutes"]
            + travel_minutes
            + 5
        )

        return {
            "distance_km": round(distance, 2),
            "delivery_minutes": delivery_minutes
        }

    # ----------------------------------
    # Recommendation ranking
    # ----------------------------------

    @staticmethod
    def calculate_score(
        dish,
        budget,
        spice=None,
        quantity=1
    ):

        quality = dish["quality_score"]

        total_price = (
            dish["price"] * quantity
        )

        affordability = max(
            0,
            1 - total_price / budget
        )

        speed = max(
            0,
            1 - dish["prep_minutes"] / 60
        )

        if spice is None:

            spice_match = 1.0

        else:

            target = SPICE_TARGETS[spice]

            spice_match = max(
                0,
                1 - abs(
                    dish["spice_level"] - target
                ) / 5
            )

        score = (
            0.40 * quality
            + 0.25 * affordability
            + 0.20 * speed
            + 0.15 * spice_match
        )

        return round(score, 4)

    # ----------------------------------
    # Main recommendation function
    # ----------------------------------

    def recommend(
        self,
        city,
        diet,
        budget,
        allergens=None,
        spice=None,
        cuisine=None,
        dish_name=None,
        restaurant_id=None,
        quantity=1,
        max_delivery_minutes=None,
        user_lat=None,
        user_lng=None,
        strict_spice=False,
        limit=10,
        price_quotes=None,
        restaurant_open=None,
        rescue_only=False
    ):

        city = city.strip().casefold()
        diet = diet.strip().casefold()

        if diet not in VALID_DIETS:

            raise ValueError(
                "Unsupported dietary profile"
            )

        if (
            isinstance(budget, bool)
            or not isinstance(budget, (int, float))
            or not math.isfinite(budget)
            or budget <= 0
        ):

            raise ValueError(
                "Budget must be positive"
            )

        if type(quantity) is not int or quantity < 1:

            raise ValueError(
                "Quantity must be a positive integer"
            )

        if type(limit) is not int or limit < 1:

            raise ValueError(
                "Limit must be a positive integer"
            )

        if allergens is None:
            allergens = []

        if not isinstance(allergens, list):

            raise ValueError(
                "Allergens must be a list"
            )

        excluded_allergens = {
            a.strip().casefold()
            for a in allergens
        }

        unknown = (
            excluded_allergens
            - VALID_ALLERGENS
        )

        if unknown:

            raise ValueError(
                f"Unsupported allergens: {unknown}"
            )

        if spice is not None:

            spice = spice.strip().casefold()

            if spice not in SPICE_TARGETS:

                raise ValueError(
                    "Unsupported spice preference"
                )

        if strict_spice and spice is None:

            raise ValueError(
                "Strict spice requires a preference"
            )

        if (user_lat is None) != (user_lng is None):

            raise ValueError(
                "Both coordinates are required"
            )

        if user_lat is not None:

            if not (
                math.isfinite(user_lat)
                and math.isfinite(user_lng)
                and -90 <= user_lat <= 90
                and -180 <= user_lng <= 180
            ):

                raise ValueError(
                    "Invalid coordinates"
                )

        if max_delivery_minutes is not None:

            if max_delivery_minutes <= 0:

                raise ValueError(
                    "Delivery limit must be positive"
                )

            if user_lat is None:

                raise ValueError(
                    "Coordinates required for delivery filtering"
                )

        if city not in self.city_index:

            raise ValueError(
                f"Unsupported city: {city}"
            )

        candidates = self.city_index[city]

        rejected = Counter()
        results = []

        for dish in candidates:

            restaurant = self.restaurant_map[
                dish["restaurant_id"]
            ]

            if (
                price_quotes is not None
                and dish["id"] not in price_quotes
            ):
                rejected["dish_unavailable"] += 1
                continue

            quote = (
                price_quotes.get(dish["id"])
                if price_quotes is not None
                else None
            )

            if rescue_only and (
                not quote
                or not quote.get("is_rescue_offer")
            ):
                rejected["not_rescue_offer"] += 1
                continue

            available = (
                restaurant_open.get(
                    restaurant["id"], False
                )
                if restaurant_open is not None
                else restaurant["is_open"]
            )

            # 1. Restaurant availability
            if not available:

                rejected["restaurant_closed"] += 1
                continue

            # 2. Dietary restriction

            if diet not in dish["compatible_diets"]:

                rejected["diet_violation"] += 1
                continue

            # 3. Allergen restriction

            dish_allergens = set(
                dish["allergens"]
            )

            if excluded_allergens & dish_allergens:

                rejected["allergen_violation"] += 1
                continue

            # Apply server-calculated live pricing.
            # Copy the dish to avoid modifying cached data.
            if quote is not None:
                dish = {
                    **dish,
                    "price": quote["unit_price"]
                }

            # 4. Budget restriction
            total_price = (
                dish["price"] * quantity
            )

            if total_price > budget:

                rejected["budget_violation"] += 1
                continue

            # 5. Specific restaurant

            if (
                restaurant_id
                and dish["restaurant_id"]
                != restaurant_id
            ):

                rejected["restaurant_mismatch"] += 1
                continue

            # 6. Cuisine

            if cuisine and (
                cuisine.casefold()
                not in dish["cuisine"].casefold()
            ):

                rejected["cuisine_mismatch"] += 1
                continue

            # 7. Dish name

            if dish_name and (
                dish_name.casefold()
                not in dish["name"].casefold()
            ):

                rejected["dish_name_mismatch"] += 1
                continue

            # 8. Strict spice requirement

            if strict_spice and (
                dish["spice_category"] != spice
            ):

                rejected["spice_mismatch"] += 1
                continue

            # 9. Delivery time

            delivery = None

            if user_lat is not None:

                delivery = self.estimate_delivery(
                    dish,
                    user_lat,
                    user_lng
                )

                if (
                    max_delivery_minutes is not None
                    and delivery["delivery_minutes"]
                    > max_delivery_minutes
                ):

                    rejected["delivery_too_slow"] += 1
                    continue

            # 10. Ranking

            score = self.calculate_score(
                dish,
                budget,
                spice,
                quantity
            )

            # Only return selected trusted fields.
            # Restaurant descriptions are excluded.

            result = {
                "dish_id": dish["id"],
                "dish_name": dish["name"],
                "restaurant_id": restaurant["id"],
                "restaurant_name": restaurant["name"],
                "city": dish["city"],
                "cuisine": dish["cuisine"],
                "veg_type": dish["veg_type"],
                "jain_friendly": dish["jain_friendly"],
                "allergens": dish["allergens"],
                "price": dish["price"],
                "quantity": quantity,
                "total_price": total_price,
                "spice_level": dish["spice_level"],
                "spice_category": dish["spice_category"],
                "prep_minutes": dish["prep_minutes"],
                "dish_rating": dish["rating"],
                "restaurant_rating": restaurant["rating"],
                "recommendation_score": score,
                "delivery": delivery
            }

            if quote is not None:

                result.update({
                    key: value
                    for key, value in quote.items()
                    if key != "unit_price"
                })

            results.append(result)

        results.sort(
            key=lambda d: (
                -d["recommendation_score"],
                d["total_price"],
                d["dish_id"]
            )
        )

        return {
            "city": city,
            "total_candidates": len(candidates),
            "eligible_dishes": len(results),
            "returned_dishes": min(
                len(results), limit
            ),
            "rejection_summary": dict(rejected),
            "recommendations": results[:limit]
        }