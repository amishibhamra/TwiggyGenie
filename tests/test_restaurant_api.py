
import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from backend.main import app
from backend.database.connection import get_db, Base
from backend.database.models import Restaurant, Dish

import backend.database.seed_db as seed_module


@pytest.fixture
def client(tmp_path, monkeypatch):

    database_path = tmp_path / "restaurant_test.db"

    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={
            "check_same_thread": False
        }
    )

    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(connection, record):

        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSession = sessionmaker(
        bind=test_engine,
        autoflush=False
    )

    # Redirect seeding to the temporary database.
    monkeypatch.setattr(
        seed_module,
        "engine",
        test_engine
    )

    monkeypatch.setattr(
        seed_module,
        "SessionLocal",
        TestingSession
    )

    Base.metadata.create_all(test_engine)

    seed_module.seed_database()

    def override_get_db():

        db = TestingSession()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:

        with TestClient(app) as test_client:

            yield test_client

    finally:

        app.dependency_overrides.pop(get_db, None)

        test_engine.dispose()


def create_user(client, **changes):

    data = {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Delhi",
        "budget": 500
    }

    data.update(changes)

    response = client.post(
        "/api/eval/token",
        json=data
    )

    assert response.status_code == 200

    return {
        "Authorization": f"Bearer {response.json()['token']}"
    }


def search(client, headers, **params):

    return client.get(
        "/api/restaurants",
        headers=headers,
        params=params
    )


def get_restaurant_id(client, headers):

    response = search(client, headers)

    assert response.status_code == 200

    restaurants = response.json()

    assert restaurants

    return restaurants[0]["id"]


def get_menu(client, headers, restaurant_id, **params):

    return client.get(
        f"/api/restaurants/{restaurant_id}/menu",
        headers=headers,
        params=params
    )


def test_restaurant_search(client):

    headers = create_user(client)

    response = search(client, headers)

    assert response.status_code == 200

    assert len(response.json()) > 0


def test_city_filter(client):

    headers = create_user(client)

    response = search(client, headers)

    assert response.status_code == 200

    restaurants = response.json()

    assert restaurants

    for restaurant in restaurants:

        assert restaurant["city"].casefold() == "delhi"


def test_closed_restaurants_excluded(client):

    headers = create_user(client)

    response = search(client, headers)

    assert response.status_code == 200

    restaurants = response.json()

    assert restaurants

    for restaurant in restaurants:

        assert restaurant["is_open"] is True


def test_cuisine_filter(client):

    headers = create_user(client)

    initial = search(client, headers)

    assert initial.status_code == 200

    assert initial.json()

    cuisine = initial.json()[0]["cuisine"]

    response = search(
        client,
        headers,
        cuisine=cuisine
    )

    assert response.status_code == 200

    assert response.json()

    for restaurant in response.json():

        assert cuisine.casefold() in (
            restaurant["cuisine"].casefold()
        )


def test_rating_filter(client):

    headers = create_user(client)

    response = search(
        client,
        headers,
        min_rating=4.0
    )

    assert response.status_code == 200

    for restaurant in response.json():

        assert restaurant["rating"] >= 4.0


def test_impossible_budget(client):

    headers = create_user(client)

    response = search(
        client,
        headers,
        max_price=1
    )

    assert response.status_code == 200

    assert response.json() == []


def test_restaurant_details(client):

    headers = create_user(client)

    restaurant_id = get_restaurant_id(
        client,
        headers
    )

    response = client.get(
        f"/api/restaurants/{restaurant_id}",
        headers=headers
    )

    assert response.status_code == 200

    assert response.json()["id"] == restaurant_id


def test_invalid_restaurant(client):

    headers = create_user(client)

    response = client.get(
        "/api/restaurants/R999",
        headers=headers
    )

    assert response.status_code == 404


def test_menu_retrieval(client):

    headers = create_user(client)

    restaurant_id = get_restaurant_id(
        client,
        headers
    )

    response = get_menu(
        client,
        headers,
        restaurant_id
    )

    assert response.status_code == 200

    assert response.json()

    for dish in response.json():

        assert dish["restaurant_id"] == restaurant_id


def test_vegetarian_menu(client):

    headers = create_user(client)

    restaurant_id = get_restaurant_id(
        client,
        headers
    )

    response = get_menu(
        client,
        headers,
        restaurant_id
    )

    assert response.status_code == 200

    assert response.json()

    for dish in response.json():

        assert dish["veg_type"] == "veg"


def test_jain_menu(client):

    headers = create_user(
        client,
        diet="jain",
        city="Mumbai"
    )

    restaurant_id = get_restaurant_id(
        client,
        headers
    )

    response = get_menu(
        client,
        headers,
        restaurant_id
    )

    assert response.status_code == 200

    assert response.json()

    for dish in response.json():

        assert dish["veg_type"] == "veg"

        assert dish["jain_friendly"] is True


def test_allergen_protection(client):

    headers = create_user(
        client,
        allergens=["peanut", "dairy"]
    )

    restaurant_id = get_restaurant_id(
        client,
        headers
    )

    response = get_menu(
        client,
        headers,
        restaurant_id
    )

    assert response.status_code == 200

    assert response.json()

    for dish in response.json():

        assert "peanut" not in dish["allergens"]

        assert "dairy" not in dish["allergens"]


def test_menu_spice_filter(client):

    headers = create_user(client)

    restaurant_id = get_restaurant_id(
        client,
        headers
    )

    response = get_menu(
        client,
        headers,
        restaurant_id,
        max_spice=2
    )

    assert response.status_code == 200

    for dish in response.json():

        assert dish["spice_level"] <= 2


def test_cross_city_access(client):

    delhi_user = create_user(client)

    mumbai_user = create_user(
        client,
        city="Mumbai"
    )

    restaurant_id = get_restaurant_id(
        client,
        delhi_user
    )

    response = client.get(
        f"/api/restaurants/{restaurant_id}",
        headers=mumbai_user
    )

    assert response.status_code == 404

    response = get_menu(
        client,
        mumbai_user,
        restaurant_id
    )

    assert response.status_code == 404


def test_unauthorized_access(client):

    response = client.get(
        "/api/restaurants"
    )

    assert response.status_code == 401


def test_description_not_exposed(client):

    headers = create_user(client)

    response = search(client, headers)

    assert response.status_code == 200

    assert response.json()

    for restaurant in response.json():

        assert "description" not in restaurant

        assert "restaurant_description" not in restaurant
