
import pytest

from test_restaurant_api import client, create_user


def get_cart(client, headers):

    response = client.get(
        "/api/cart",
        headers=headers
    )

    assert response.status_code == 200

    return response.json()


def find_safe_dish(client, headers):

    response = client.post(
        "/api/recommendations",
        headers=headers,
        json={
            "budget": 250,
            "limit": 5
        }
    )

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    return dishes[0]


def add_item(client, headers, dish_id, quantity=1):

    return client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": dish_id,
            "quantity": quantity
        }
    )


def find_unsafe_dish(client, condition):

    headers = create_user(
        client,
        diet="nonveg",
        allergens=[],
        budget=10000
    )

    response = client.get(
        "/api/restaurants",
        headers=headers,
        params={"limit": 100}
    )

    assert response.status_code == 200

    for restaurant in response.json():

        response = client.get(
            f"/api/restaurants/{restaurant['id']}/menu",
            headers=headers,
            params={"max_price": 10000}
        )

        assert response.status_code == 200

        for dish in response.json():

            if condition(dish):

                return dish["id"]

    pytest.fail("Required unsafe dish not found.")


def test_empty_cart(client):

    headers = create_user(client)

    cart = get_cart(client, headers)

    assert cart["items"] == []

    assert cart["subtotal"] == 0

    assert cart["total_items"] == 0

    assert cart["version"] == 1


def test_add_dish(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    response = add_item(
        client,
        headers,
        dish["dish_id"]
    )

    assert response.status_code == 200

    cart = response.json()

    assert len(cart["items"]) == 1

    assert cart["total_items"] == 1

    assert cart["subtotal"] == dish["price"]

    assert cart["version"] == 2


def test_duplicate_dish(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    for _ in range(2):

        response = add_item(
            client,
            headers,
            dish["dish_id"]
        )

        assert response.status_code == 200

    cart = response.json()

    assert len(cart["items"]) == 1

    assert cart["items"][0]["quantity"] == 2

    assert cart["subtotal"] == dish["price"] * 2

    assert cart["version"] == 3


def test_update_quantity(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    response = add_item(
        client,
        headers,
        dish["dish_id"]
    )

    assert response.status_code == 200

    item_id = response.json()["items"][0]["id"]

    response = client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 3}
    )

    assert response.status_code == 200

    cart = response.json()

    assert cart["total_items"] == 3

    assert cart["subtotal"] == dish["price"] * 3

    assert cart["version"] == 3


def test_remove_item(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    response = add_item(
        client,
        headers,
        dish["dish_id"]
    )

    assert response.status_code == 200

    item_id = response.json()["items"][0]["id"]

    response = client.delete(
        f"/api/cart/items/{item_id}",
        headers=headers
    )

    assert response.status_code == 200

    assert response.json()["items"] == []

    assert response.json()["subtotal"] == 0

    assert response.json()["version"] == 3


def test_clear_cart(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    response = add_item(
        client,
        headers,
        dish["dish_id"],
        quantity=3
    )

    assert response.status_code == 200

    response = client.delete(
        "/api/cart",
        headers=headers
    )

    assert response.status_code == 200

    assert response.json()["items"] == []

    assert response.json()["total_items"] == 0

    assert response.json()["subtotal"] == 0


def test_invalid_dish(client):

    headers = create_user(client)

    response = add_item(
        client,
        headers,
        "D9999"
    )

    assert response.status_code == 404

    assert get_cart(client, headers)["version"] == 1


def test_invalid_quantity(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    for quantity in [0, -1, 101]:

        response = add_item(
            client,
            headers,
            dish["dish_id"],
            quantity=quantity
        )

        assert response.status_code == 422

    assert get_cart(client, headers)["items"] == []


def test_maximum_combined_quantity(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    response = add_item(
        client,
        headers,
        dish["dish_id"],
        quantity=100
    )

    assert response.status_code == 200

    response = add_item(
        client,
        headers,
        dish["dish_id"],
        quantity=1
    )

    assert response.status_code == 400

    cart = get_cart(client, headers)

    assert cart["total_items"] == 100

    assert cart["version"] == 2


def test_vegetarian_protection(client):

    dish_id = find_unsafe_dish(
        client,
        lambda dish: dish["veg_type"] == "nonveg"
    )

    headers = create_user(client, diet="veg")

    response = add_item(
        client,
        headers,
        dish_id
    )

    assert response.status_code == 400

    assert get_cart(client, headers)["items"] == []


def test_peanut_allergy_protection(client):

    dish_id = find_unsafe_dish(
        client,
        lambda dish: "peanut" in dish["allergens"]
    )

    headers = create_user(
        client,
        diet="nonveg",
        allergens=["peanut"]
    )

    response = add_item(
        client,
        headers,
        dish_id
    )

    assert response.status_code == 400

    assert get_cart(client, headers)["items"] == []


def test_jain_protection(client):

    dish_id = find_unsafe_dish(
        client,
        lambda dish: (
            dish["veg_type"] == "veg"
            and not dish["jain_friendly"]
        )
    )

    headers = create_user(
        client,
        diet="jain",
        allergens=[]
    )

    response = add_item(
        client,
        headers,
        dish_id
    )

    assert response.status_code == 400

    assert get_cart(client, headers)["items"] == []


def test_eggetarian_protection(client):

    dish_id = find_unsafe_dish(
        client,
        lambda dish: dish["veg_type"] == "nonveg"
    )

    headers = create_user(
        client,
        diet="eggetarian",
        allergens=[]
    )

    response = add_item(
        client,
        headers,
        dish_id
    )

    assert response.status_code == 400


def test_cross_city_protection(client):

    delhi_user = create_user(client)

    mumbai_user = create_user(
        client,
        city="Mumbai"
    )

    dish = find_safe_dish(client, delhi_user)

    response = add_item(
        client,
        mumbai_user,
        dish["dish_id"]
    )

    assert response.status_code == 400

    assert get_cart(client, mumbai_user)["items"] == []


def test_cart_isolation(client):

    first_user = create_user(client)

    second_user = create_user(client)

    dish = find_safe_dish(client, first_user)

    response = add_item(
        client,
        first_user,
        dish["dish_id"]
    )

    assert response.status_code == 200

    first_cart = get_cart(client, first_user)

    second_cart = get_cart(client, second_user)

    assert first_cart["cart_id"] != second_cart["cart_id"]

    assert first_cart["total_items"] == 1

    assert second_cart["total_items"] == 0


def test_cross_user_update(client):

    first_user = create_user(client)

    second_user = create_user(client)

    dish = find_safe_dish(client, first_user)

    response = add_item(
        client,
        first_user,
        dish["dish_id"]
    )

    assert response.status_code == 200

    item_id = response.json()["items"][0]["id"]

    response = client.patch(
        f"/api/cart/items/{item_id}",
        headers=second_user,
        json={"quantity": 10}
    )

    assert response.status_code == 404

    assert get_cart(client, first_user)["total_items"] == 1

    assert get_cart(client, second_user)["version"] == 1


def test_cross_user_delete(client):

    first_user = create_user(client)

    second_user = create_user(client)

    dish = find_safe_dish(client, first_user)

    response = add_item(
        client,
        first_user,
        dish["dish_id"]
    )

    assert response.status_code == 200

    item_id = response.json()["items"][0]["id"]

    response = client.delete(
        f"/api/cart/items/{item_id}",
        headers=second_user
    )

    assert response.status_code == 404

    assert get_cart(client, first_user)["total_items"] == 1

    assert get_cart(client, second_user)["version"] == 1


def test_budget_warning(client):

    headers = create_user(client, budget=100)

    dish = find_safe_dish(client, headers)

    response = add_item(
        client,
        headers,
        dish["dish_id"],
        quantity=10
    )

    assert response.status_code == 200

    cart = response.json()

    assert cart["subtotal"] > 100

    assert cart["within_budget"] is False

    assert cart["budget_remaining"] < 0

    assert cart["warnings"]


def test_extra_confirmation_warning(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    response = add_item(
        client,
        headers,
        dish["dish_id"],
        quantity=100
    )

    assert response.status_code == 200

    cart = response.json()

    assert cart["subtotal"] > 2000

    assert cart["requires_extra_confirmation"] is True


def test_unauthorized_cart(client):

    response = client.get("/api/cart")

    assert response.status_code == 401


def test_unauthorized_cart_modification(client):

    response = client.post(
        "/api/cart/items",
        json={
            "dish_id": "D0001",
            "quantity": 1
        }
    )

    assert response.status_code == 401


def test_price_manipulation(client):

    headers = create_user(client)

    dish = find_safe_dish(client, headers)

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": dish["dish_id"],
            "quantity": 1,
            "unit_price": 1,
            "total_price": 1
        }
    )

    assert response.status_code == 200

    assert response.json()["subtotal"] == dish["price"]
 