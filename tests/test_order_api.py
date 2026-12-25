
from test_restaurant_api import client, create_user


def prepare_cart(client, headers, quantity=1):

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

    dish = dishes[0]

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": dish["dish_id"],
            "quantity": quantity
        }
    )

    assert response.status_code == 200

    return dish


def preview(client, headers, **data):

    return client.post(
        "/api/orders/preview",
        headers=headers,
        json=data
    )


def place(
    client,
    headers,
    confirmation_id,
    confirmed=True,
    extra_confirmed=False
):

    return client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": confirmation_id,
            "confirmed": confirmed,
            "extra_confirmed": extra_confirmed
        }
    )


def get_cart(client, headers):

    response = client.get(
        "/api/cart",
        headers=headers
    )

    assert response.status_code == 200

    return response.json()


def test_empty_cart_preview(client):

    headers = create_user(client)

    response = preview(client, headers)

    assert response.status_code == 400


def test_valid_order_preview(client):

    headers = create_user(client)

    dish = prepare_cart(client, headers)

    response = preview(client, headers)

    assert response.status_code == 200

    data = response.json()

    assert data["confirmation_id"]

    assert data["total"] == dish["price"]

    assert data["requires_confirmation"] is True

    assert data["estimated_delivery_minutes"] > 0

    assert data["expires_at"]


def test_preview_does_not_clear_cart(client):

    headers = create_user(client)

    prepare_cart(client, headers)

    response = preview(client, headers)

    assert response.status_code == 200

    assert get_cart(client, headers)["total_items"] == 1


def test_insufficient_budget(client):

    headers = create_user(client)

    prepare_cart(client, headers)

    response = preview(
        client,
        headers,
        budget=1
    )

    assert response.status_code == 400


def test_invalid_delivery_address(client):

    headers = create_user(client)

    prepare_cart(client, headers)

    response = preview(
        client,
        headers,
        address_id="invalid-address"
    )

    assert response.status_code == 404


def test_order_without_confirmation(client):

    headers = create_user(client)

    prepare_cart(client, headers)

    response = preview(client, headers)

    assert response.status_code == 200

    confirmation_id = response.json()["confirmation_id"]

    response = place(
        client,
        headers,
        confirmation_id,
        confirmed=False
    )

    assert response.status_code == 400

    assert get_cart(client, headers)["total_items"] == 1


def test_invalid_confirmation_id(client):

    headers = create_user(client)

    response = place(
        client,
        headers,
        "invalid-confirmation"
    )

    assert response.status_code == 404


def test_successful_order(client):

    headers = create_user(client)

    dish = prepare_cart(client, headers)

    response = preview(client, headers)

    assert response.status_code == 200

    confirmation_id = response.json()["confirmation_id"]

    response = place(
        client,
        headers,
        confirmation_id
    )

    assert response.status_code == 201

    order = response.json()

    assert order["order_id"]

    assert order["status"] == "PLACED"

    assert order["total"] == dish["price"]

    assert order["confirmation_id"] == confirmation_id


def test_cart_cleared_after_order(client):

    headers = create_user(client)

    prepare_cart(client, headers)

    response = preview(client, headers)

    assert response.status_code == 200

    confirmation_id = response.json()["confirmation_id"]

    response = place(
        client,
        headers,
        confirmation_id
    )

    assert response.status_code == 201

    cart = get_cart(client, headers)

    assert cart["items"] == []

    assert cart["subtotal"] == 0

    assert cart["total_items"] == 0


def test_duplicate_order_prevention(client):

    headers = create_user(client)

    prepare_cart(client, headers)

    response = preview(client, headers)

    assert response.status_code == 200

    confirmation_id = response.json()["confirmation_id"]

    first = place(
        client,
        headers,
        confirmation_id
    )

    assert first.status_code == 201

    second = place(
        client,
        headers,
        confirmation_id
    )

    assert second.status_code == 409


def test_cross_user_confirmation(client):

    first_user = create_user(client)

    second_user = create_user(client)

    prepare_cart(client, first_user)

    response = preview(client, first_user)

    assert response.status_code == 200

    confirmation_id = response.json()["confirmation_id"]

    response = place(
        client,
        second_user,
        confirmation_id
    )

    assert response.status_code == 404

    assert get_cart(client, first_user)["total_items"] == 1


def test_cart_change_invalidates_confirmation(client):

    headers = create_user(client)

    dish = prepare_cart(client, headers)

    response = preview(client, headers)

    assert response.status_code == 200

    confirmation_id = response.json()["confirmation_id"]

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": dish["dish_id"],
            "quantity": 1
        }
    )

    assert response.status_code == 200

    response = place(
        client,
        headers,
        confirmation_id
    )

    assert response.status_code == 409

    assert get_cart(client, headers)["total_items"] == 2


def test_expensive_order_requires_extra_confirmation(client):

    headers = create_user(client)

    prepare_cart(
        client,
        headers,
        quantity=100
    )

    response = preview(
        client,
        headers,
        budget=50000
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] > 2000

    assert data["requires_extra_confirmation"] is True

    response = place(
        client,
        headers,
        data["confirmation_id"],
        confirmed=True,
        extra_confirmed=False
    )

    assert response.status_code == 400

    assert get_cart(client, headers)["total_items"] == 100


def test_expensive_order_with_extra_confirmation(client):

    headers = create_user(client)

    prepare_cart(
        client,
        headers,
        quantity=100
    )

    response = preview(
        client,
        headers,
        budget=50000
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] > 2000

    response = place(
        client,
        headers,
        data["confirmation_id"],
        confirmed=True,
        extra_confirmed=True
    )

    assert response.status_code == 201

    assert response.json()["total"] > 2000


def test_unauthorized_preview(client):

    response = client.post(
        "/api/orders/preview",
        json={}
    )

    assert response.status_code == 401


def test_unauthorized_order_placement(client):

    response = client.post(
        "/api/orders/place",
        json={
            "confirmation_id": "invalid",
            "confirmed": True
        }
    )

    assert response.status_code == 401
