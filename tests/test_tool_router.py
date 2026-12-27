import pytest

from backend.agent.tool_router import ToolRouter


router = ToolRouter()


@pytest.mark.parametrize(
    "intent, expected_tool",
    [
        ("view_cart", "view_cart"),
        ("clear_cart", "clear_cart"),
        ("preview_order", "preview_order"),
        ("get_order_history", "get_order_history"),
        ("search_restaurants", "search_restaurants")
    ]
)
def test_simple_routing(intent, expected_tool):

    result = router.route({
        "intent": intent
    })

    assert result["action"] == "tool_call"

    assert result["tool"] == expected_tool


def test_food_recommendation():

    result = router.route(
        {
            "intent": "recommend_food",
            "diet": "veg",
            "budget": 300,
            "spice": "spicy",
            "allergens": ["peanut"],
            "max_delivery_minutes": 30
        },
        {
            "profile_diet": "veg"
        }
    )

    assert result["tool"] == "recommend_food"

    args = result["arguments"]

    assert args["budget"] == 300
    assert args["spice"] == "spicy"
    assert args["allergens"] == ["peanut"]
    assert args["max_delivery_minutes"] == 30
    assert args["strict_spice"] is True


def test_diet_mismatch_requires_policy():

    result = router.route(
        {
            "intent": "recommend_food",
            "diet": "jain"
        },
        {
            "profile_diet": "veg"
        }
    )

    assert result["action"] == "policy_required"
    assert result["tool"] is None


def test_constrained_restaurant_search():

    result = router.route({
        "intent": "search_restaurants",
        "allergens": ["peanut"]
    })

    assert result["action"] == "policy_required"


def test_search_cuisine():

    result = router.route({
        "intent": "search_restaurants",
        "cuisine": "Chinese"
    })

    assert result["arguments"]["cuisine"] == "Chinese"


def test_menu_with_restaurant():

    result = router.route(
        {"intent": "get_menu"},
        {"selected_restaurant_id": "R001"}
    )

    assert result["tool"] == "get_menu"

    assert (
        result["arguments"]["restaurant_id"]
        == "R001"
    )


def test_menu_without_restaurant():

    result = router.route({
        "intent": "get_menu"
    })

    assert result["action"] == "clarify"


def test_add_selected_dish():

    result = router.route(
        {
            "intent": "add_to_cart",
            "quantity": 2
        },
        {
            "selected_dish_id": "D0001"
        }
    )

    assert result["tool"] == "add_to_cart"

    assert result["arguments"] == {
        "dish_id": "D0001",
        "quantity": 2
    }


def test_add_without_selected_dish():

    result = router.route({
        "intent": "add_to_cart"
    })

    assert result["action"] == "clarify"


def test_update_quantity():

    result = router.route(
        {
            "intent": "update_cart_item",
            "quantity": 3
        },
        {
            "selected_cart_item_id": "test-item"
        }
    )

    assert result["tool"] == "update_cart_item"

    assert result["arguments"]["quantity"] == 3


def test_update_without_item():

    result = router.route({
        "intent": "update_cart_item",
        "quantity": 2
    })

    assert result["action"] == "clarify"


def test_update_without_quantity():

    result = router.route(
        {
            "intent": "update_cart_item"
        },
        {
            "selected_cart_item_id": "test-item"
        }
    )

    assert result["action"] == "clarify"


def test_remove_item():

    result = router.route(
        {
            "intent": "remove_cart_item"
        },
        {
            "selected_cart_item_id": "test-item"
        }
    )

    assert result["tool"] == "remove_cart_item"


def test_remove_without_item():

    result = router.route({
        "intent": "remove_cart_item"
    })

    assert result["action"] == "clarify"


def test_preview_budget():

    result = router.route({
        "intent": "preview_order",
        "budget": 500
    })

    assert result["tool"] == "preview_order"

    assert result["arguments"]["budget"] == 500


def test_confirmation_cannot_place_order():

    result = router.route(
        {
            "intent": "confirm_order"
        },
        {
            "confirmation_id": "test-confirmation",
            "confirmed": True
        }
    )

    assert result["action"] == "approval_required"

    assert result["tool"] is None


@pytest.mark.parametrize(
    "intent",
    ["track_order", "cancel_order"]
)
def test_order_with_id(intent):

    result = router.route(
        {
            "intent": intent
        },
        {
            "active_order_id": "test-order"
        }
    )

    assert result["tool"] == intent

    assert (
        result["arguments"]["order_id"]
        == "test-order"
    )


@pytest.mark.parametrize(
    "intent",
    ["track_order", "cancel_order"]
)
def test_order_without_id(intent):

    result = router.route({
        "intent": intent
    })

    assert result["action"] == "clarify"


def test_ambiguous_request():

    result = router.route({
        "intent": "clarify",
        "clarification_question":
            "What would you like to eat?"
    })

    assert result["action"] == "clarify"

    assert result["tool"] is None


def test_general_fallback():

    result = router.route({
        "intent": "general"
    })

    assert result["action"] == "clarify"

    assert result["tool"] is None


def test_null_arguments_removed():

    result = router.route({
        "intent": "recommend_food"
    })

    assert "budget" not in result["arguments"]

    assert "dish_name" not in result["arguments"]