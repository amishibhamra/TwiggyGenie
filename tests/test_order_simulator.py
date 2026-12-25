
from datetime import timedelta

from test_restaurant_api import client, create_user

from test_order_api import prepare_cart, preview, place

from backend.services import order_simulator
from backend.services import order_service


def create_order(client, headers):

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

    return response.json()["order_id"]


def track(client, headers, order_id):

    return client.get(
        f"/api/orders/{order_id}",
        headers=headers
    )


def cancel(client, headers, order_id):

    return client.post(
        f"/api/orders/{order_id}/cancel",
        headers=headers
    )


def simulate_elapsed(monkeypatch, seconds):

    monkeypatch.setattr(
        order_simulator,
        "get_elapsed_seconds",
        lambda order: seconds
    )

    monkeypatch.setattr(
        order_service,
        "get_elapsed_seconds",
        lambda order: seconds
    )


def test_empty_order_history(client):

    headers = create_user(client)

    response = client.get(
        "/api/orders",
        headers=headers
    )

    assert response.status_code == 200

    assert response.json()["total_orders"] == 0


def test_track_new_order(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 0)

    response = track(client, headers, order_id)

    assert response.status_code == 200

    assert response.json()["status"] == "PLACED"

    assert response.json()["can_cancel"] is True


def test_accepted_status(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 10)

    response = track(client, headers, order_id)

    assert response.status_code == 200

    assert response.json()["status"] == "ACCEPTED"


def test_preparing_status(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 20)

    response = track(client, headers, order_id)

    assert response.status_code == 200

    assert response.json()["status"] == "PREPARING"

    assert response.json()["can_cancel"] is False


def test_out_for_delivery(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 60)

    response = track(client, headers, order_id)

    assert response.status_code == 200

    assert response.json()["status"] == "OUT_FOR_DELIVERY"


def test_delivered_status(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 120)

    response = track(client, headers, order_id)

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "DELIVERED"

    assert data["simulation_remaining_seconds"] == 0

    assert data["can_cancel"] is False


def test_complete_status_history(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 120)

    response = track(client, headers, order_id)

    assert response.status_code == 200

    statuses = [
        entry["status"]
        for entry in response.json()["status_history"]
    ]

    assert statuses == [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]


def test_no_duplicate_status_history(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 120)

    first = track(client, headers, order_id)

    second = track(client, headers, order_id)

    assert first.status_code == 200

    assert second.status_code == 200

    assert len(first.json()["status_history"]) == 5

    assert len(second.json()["status_history"]) == 5


def test_successful_cancellation(client):

    headers = create_user(client)

    order_id = create_order(client, headers)

    response = cancel(client, headers, order_id)

    assert response.status_code == 200

    assert response.json()["status"] == "CANCELLED"

    assert response.json()["can_cancel"] is False


def test_cancelled_order_never_delivered(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    response = cancel(client, headers, order_id)

    assert response.status_code == 200

    simulate_elapsed(monkeypatch, 120)

    response = track(client, headers, order_id)

    assert response.status_code == 200

    assert response.json()["status"] == "CANCELLED"


def test_cancel_after_preparation(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 20)

    response = cancel(client, headers, order_id)

    assert response.status_code == 409


def test_cancel_delivered_order(client, monkeypatch):

    headers = create_user(client)

    order_id = create_order(client, headers)

    simulate_elapsed(monkeypatch, 120)

    response = cancel(client, headers, order_id)

    assert response.status_code == 409


def test_repeated_cancellation(client):

    headers = create_user(client)

    order_id = create_order(client, headers)

    first = cancel(client, headers, order_id)

    second = cancel(client, headers, order_id)

    assert first.status_code == 200

    assert second.status_code == 200

    statuses = [
        entry["status"]
        for entry in second.json()["status_history"]
    ]

    assert statuses.count("CANCELLED") == 1


def test_invalid_order_id(client):

    headers = create_user(client)

    response = track(
        client,
        headers,
        "invalid-order-id"
    )

    assert response.status_code == 404


def test_cross_user_tracking(client):

    first_user = create_user(client)

    second_user = create_user(client)

    order_id = create_order(client, first_user)

    response = track(client, second_user, order_id)

    assert response.status_code == 404


def test_cross_user_cancellation(client):

    first_user = create_user(client)

    second_user = create_user(client)

    order_id = create_order(client, first_user)

    response = cancel(client, second_user, order_id)

    assert response.status_code == 404


def test_order_history_isolation(client):

    first_user = create_user(client)

    second_user = create_user(client)

    create_order(client, first_user)

    first = client.get(
        "/api/orders",
        headers=first_user
    )

    second = client.get(
        "/api/orders",
        headers=second_user
    )

    assert first.status_code == 200

    assert second.status_code == 200

    assert first.json()["total_orders"] == 1

    assert second.json()["total_orders"] == 0


def test_unauthorized_order_history(client):

    response = client.get("/api/orders")

    assert response.status_code == 401


def test_unauthorized_tracking(client):

    response = client.get(
        "/api/orders/invalid-order"
    )

    assert response.status_code == 401


def test_unauthorized_cancellation(client):

    response = client.post(
        "/api/orders/invalid-order/cancel"
    )

    assert response.status_code == 401
