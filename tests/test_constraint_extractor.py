import pytest

from backend.agent.constraint_extractor import (
    extract_constraints,
    reconcile_intent
)


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Vegetarian food", "veg"),
        ("Jain lunch", "jain"),
        ("Non-veg dinner", "nonveg"),
        ("Eggetarian meal", "eggetarian"),
        ("Food without meat", "veg"),
        ("Something nice", None)
    ]
)
def test_diet(message, expected):

    result = extract_constraints(message)

    assert result["diet"] == expected


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Food under 300 rupees", 300),
        ("Budget of 500", 500),
        ("Under ₹250", 250),
        ("Within Rs. 400", 400),
        ("Budget of 2,000", 2000),
        ("Within 30 minutes", None),
        ("Show my cart", None),
        ("Order this", None)
    ]
)
def test_budget(message, expected):

    result = extract_constraints(message)

    assert result["budget"] == expected


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Within 30 minutes", 30),
        ("In 20 mins", 20),
        ("Under 15 minutes", 15),
        ("Under 300 rupees", None)
    ]
)
def test_delivery(message, expected):

    result = extract_constraints(message)

    assert result["max_delivery_minutes"] == expected


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Without peanuts", ["peanut"]),
        ("Dairy-free food", ["dairy"]),
        ("Allergic to shellfish", ["shellfish"]),
        ("No eggs", ["egg"]),
        ("Gluten-free lunch", ["gluten"]),
        ("Peanut allergy", ["peanut"]),
        ("Paneer tikka", [])
    ]
)
def test_allergens(message, expected):

    result = extract_constraints(message)

    assert result["allergens"] == expected


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Spicy food", "spicy"),
        ("Not spicy", "mild"),
        ("Less spicy", "mild"),
        ("Medium spicy", "medium"),
        ("Mild food", "mild")
    ]
)
def test_spice(message, expected):

    result = extract_constraints(message)

    assert result["spice"] == expected


def test_invented_budget_removed():

    result = reconcile_intent(
        "Order this",
        {
            "intent": "preview_order",
            "budget": 300
        }
    )

    assert result["budget"] is None


def test_vegetarian_is_not_dish():

    result = reconcile_intent(
        "Find vegetarian food",
        {
            "intent": "recommend_food",
            "dish_name": "vegetarian",
            "diet": None
        }
    )

    assert result["diet"] == "veg"
    assert result["dish_name"] is None


def test_jain_is_not_cuisine():

    result = reconcile_intent(
        "Find Jain food under 250 rupees",
        {
            "intent": "search_restaurants",
            "cuisine": "Jain",
            "budget": None
        }
    )

    assert result["intent"] == "recommend_food"
    assert result["diet"] == "jain"
    assert result["cuisine"] is None
    assert result["budget"] == 250


def test_explicit_allergen_preserved():

    result = reconcile_intent(
        "Food without peanuts",
        {
            "intent": "recommend_food",
            "allergens": []
        }
    )

    assert "peanut" in result["allergens"]


def test_multiple_constraints():

    result = extract_constraints(
        "Find spicy Jain food under 250 rupees "
        "within 30 minutes without peanuts"
    )

    assert result["diet"] == "jain"
    assert result["budget"] == 250
    assert result["spice"] == "spicy"
    assert result["max_delivery_minutes"] == 30
    assert result["allergens"] == ["peanut"]