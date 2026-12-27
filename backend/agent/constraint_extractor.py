import re


DIET_PATTERNS = {
    "jain": r"\bjain\b",
    "eggetarian": (
        r"\b(?:eggetarian|eggitarian|eggeterian)\b"
    ),
    "nonveg": (
        r"\b(?:non[\s-]?veg(?:etarian)?)\b"
    ),
    "veg": (
        r"\b(?:veg|vegetarian)\b"
    )
}


ALLERGEN_PATTERNS = {
    "peanut": r"\b(?:peanuts?|groundnuts?)\b",
    "tree_nut": r"\b(?:tree nuts?|almonds?|cashews?)\b",
    "dairy": r"\b(?:dairy|milk|lactose)\b",
    "egg": r"\beggs?\b",
    "gluten": r"\b(?:gluten|wheat)\b",
    "shellfish": r"\b(?:shellfish|prawns?|shrimp)\b",
    "soy": r"\b(?:soy|soya|soybeans?)\b"
}


def normalize_text(message: str) -> str:

    return " ".join(
        message.lower().strip().split()
    )


def extract_diet(text: str) -> str | None:

    # Remove explicitly negated diet labels.
    text = re.sub(
        r"\b(?:not|no)\s+"
        r"(?:jain|vegetarian|veg)\b",
        "",
        text
    )

    if re.search(
        r"\b(?:no|without)\s+"
        r"(?:meat|chicken|non[\s-]?veg)\b",
        text
    ):
        return "veg"

    for diet, pattern in DIET_PATTERNS.items():

        if re.search(pattern, text):
            return diet

    return None


def extract_budget(text: str) -> int | None:

    patterns = [
        (
            r"\b(?:under|below|within|upto|up to|"
            r"less than|at most|not more than|"
            r"maximum|max|budget(?:\s+of)?)"
            r"\s*[:=]?\s*"
            r"(?:₹|rs\.?|inr)?\s*"
            r"(\d[\d,]*)"
            r"(?![\d,.])"
            r"(?!\s*(?:minutes?|mins?|hours?|hrs?)\b)"
        ),
        r"(?:₹|rs\.?|inr)\s*(\d[\d,]*)(?![\d,.])",
        r"\b(\d[\d,]*)\s*(?:rupees?|inr)\b"
    ]

    for pattern in patterns:

        match = re.search(pattern, text)

        if match:

            value = int(
                match.group(1).replace(",", "")
            )

            if value > 0:
                return value

    return None


def extract_delivery_time(
    text: str
) -> int | None:

    patterns = [
        (
            r"\b(?:within|under|in|less than|"
            r"at most|maximum)\s+"
            r"(\d+)\s*(?:minutes?|mins?)\b"
        ),
        (
            r"\b(\d+)\s*(?:minutes?|mins?)"
            r"\s*(?:delivery|or less)\b"
        )
    ]

    for pattern in patterns:

        match = re.search(pattern, text)

        if match:

            value = int(match.group(1))

            if value > 0:
                return value

    return None


def extract_spice(text: str) -> str | None:

    if re.search(
        r"\b(?:not spicy|non[\s-]?spicy|"
        r"less spicy|no spice|mild)\b",
        text
    ):
        return "mild"

    if re.search(
        r"\b(?:medium spicy|medium spice|"
        r"moderately spicy)\b",
        text
    ):
        return "medium"

    if re.search(r"\bspicy\b", text):
        return "spicy"

    return None


def extract_allergens(text: str) -> list[str]:

    allergens = set()

    for allergen, pattern in ALLERGEN_PATTERNS.items():

        exclusion_pattern = (
            r"\b(?:no|without|avoid|exclude|"
            r"allergic to|allergy to)\s+"
            + pattern
        )

        allergy_pattern = (
            pattern
            + r"\s*(?:allergy|allergic|free)\b"
        )

        hyphen_free_pattern = (
            pattern + r"-free\b"
        )

        if (
            re.search(exclusion_pattern, text)
            or re.search(allergy_pattern, text)
            or re.search(hyphen_free_pattern, text)
        ):
            allergens.add(allergen)

    return sorted(allergens)


def extract_constraints(message: str) -> dict:

    text = normalize_text(message)

    return {
        "diet": extract_diet(text),
        "budget": extract_budget(text),
        "spice": extract_spice(text),
        "allergens": extract_allergens(text),
        "max_delivery_minutes": (
            extract_delivery_time(text)
        )
    }


def reconcile_intent(
    message: str,
    model_data: dict
) -> dict:

    text = normalize_text(message)

    constraints = extract_constraints(message)

    data = dict(model_data)

    # Do not trust an invented monetary limit.
    data["budget"] = constraints["budget"]

    # Do not trust an invented delivery deadline.
    data["max_delivery_minutes"] = (
        constraints["max_delivery_minutes"]
    )

    # Explicit dietary requirements take priority.
    if constraints["diet"] is not None:
        data["diet"] = constraints["diet"]

    if constraints["spice"] is not None:
        data["spice"] = constraints["spice"]

    # Never discard an explicitly detected allergen.
    data["allergens"] = sorted(
        set(data.get("allergens") or [])
        | set(constraints["allergens"])
    )

    diet_labels = {
        "veg",
        "vegetarian",
        "jain",
        "eggetarian",
        "nonveg",
        "non-veg",
        "non vegetarian",
        "non-vegetarian"
    }

    # Diet names are not dish or cuisine names.
    for field in ("dish_name", "cuisine"):

        value = data.get(field)

        if (
            isinstance(value, str)
            and value.strip().lower() in diet_labels
        ):
            data[field] = None

    food_request = re.search(
        r"\b(?:food|meal|lunch|dinner|"
        r"breakfast|snack|dish|dishes)\b",
        text
    )

    restaurant_request = re.search(
        r"\b(?:restaurant|restaurants|"
        r"outlet|outlets)\b",
        text
    )

    # Food discovery is different from
    # explicitly searching for restaurants.
    if (
        food_request
        and not restaurant_request
        and data.get("intent") == "search_restaurants"
    ):
        data["intent"] = "recommend_food"

    if data.get("intent") != "clarify":
        data["clarification_question"] = None

    return data