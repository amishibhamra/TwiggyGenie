from collections import defaultdict

from backend.database.bonus_models import DishReview

from backend.database.models import (
    Dish,
    Restaurant
)


def get_taste_profile(db, user_id):

    rows = (
        db.query(
            DishReview,
            Dish,
            Restaurant
        )
        .join(
            Dish,
            Dish.id == DishReview.dish_id
        )
        .join(
            Restaurant,
            Restaurant.id == Dish.restaurant_id
        )
        .filter(
            DishReview.user_id == user_id
        )
        .all()
    )

    cuisine_scores = defaultdict(list)
    dish_scores = defaultdict(list)
    spice_scores = defaultdict(list)

    for review, dish, restaurant in rows:

        combined_score = (
            0.5 * review.rating
            + 0.3 * review.taste_rating
            + 0.1 * review.portion_rating
            + 0.1 * review.spice_satisfaction
        )

        cuisines = restaurant.cuisine or []

        if isinstance(cuisines, str):
            cuisines = [cuisines]

        for cuisine in cuisines:

            cuisine_scores[
                cuisine.casefold()
            ].append(combined_score)

        dish_scores[dish.id].append(
            combined_score
        )

        spice_scores[
            str(dish.spice_level)
        ].append(review.spice_satisfaction)

    def summarize(scores):

        return {
            key: {
                "score": round(
                    sum(values) / len(values),
                    2
                ),
                "rating_count": len(values)
            }
            for key, values in scores.items()
        }

    cuisines = summarize(cuisine_scores)
    dishes = summarize(dish_scores)
    spice = summarize(spice_scores)

    favorite_cuisines = sorted(
        cuisines,
        key=lambda key: cuisines[key]["score"],
        reverse=True
    )

    return {
        "total_reviews": len(rows),
        "favorite_cuisines": favorite_cuisines,
        "cuisine_preferences": cuisines,
        "dish_preferences": dishes,
        "spice_preferences": spice,
        "personalization_enabled": bool(rows)
    }


def preference_adjustment(preference):

    if not preference:
        return 0.0

    score = preference["score"]
    count = preference["rating_count"]

    # Reduce the impact of very limited feedback.

    confidence = count / (count + 3)

    # Positive for liked food, negative for disliked food.

    return ((score - 3) / 2) * confidence


def personalize_recommendations(
    db,
    user_id,
    recommendations
):

    profile = get_taste_profile(
        db,
        user_id
    )

    if not profile["personalization_enabled"]:

        return recommendations

    personalized = []

    for item in recommendations:

        dish = dict(item)

        dish_preference = (
            profile["dish_preferences"].get(
                dish["dish_id"]
            )
        )

        cuisine = dish.get("cuisine", "")

        if isinstance(cuisine, str):
            cuisines = [cuisine]
        elif isinstance(cuisine, list):
            cuisines = cuisine
        else:
            cuisines = []

        cuisine_adjustments = [
            preference_adjustment(
                profile["cuisine_preferences"].get(
                    name.casefold()
                )
            )
            for name in cuisines
        ]

        cuisine_adjustment = (
            sum(cuisine_adjustments)
            / len(cuisine_adjustments)
            if cuisine_adjustments else 0.0
        )

        spice_adjustment = preference_adjustment(
            profile["spice_preferences"].get(
                str(dish.get("spice_level"))
            )
        )

        boost = (
            0.08 * preference_adjustment(
                dish_preference
            )
            + 0.08 * cuisine_adjustment
            + 0.04 * spice_adjustment
        )

        original_score = float(
            dish.get("recommendation_score", 0)
        )

        dish["original_recommendation_score"] = (
            original_score
        )

        dish["personalization_adjustment"] = round(
            boost,
            4
        )

        dish["recommendation_score"] = round(
            max(
                0.0,
                min(1.0, original_score + boost)
            ),
            4
        )

        personalized.append(dish)

    personalized.sort(
        key=lambda item: item["recommendation_score"],
        reverse=True
    )

    return personalized