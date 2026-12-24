
import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.main import app
from backend.database.connection import get_db
from backend.database.models import User


@pytest.fixture
def client(tmp_path):

    database_path = tmp_path / "recommendation_test.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False
        }
    )

    User.metadata.create_all(engine)

    TestingSession = sessionmaker(bind=engine)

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

        engine.dispose()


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


def recommend(client, headers, **data):

    return client.post(
        "/api/recommendations",
        headers=headers,
        json=data
    )


def test_recommendations_success(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        limit=5
    )

    assert response.status_code == 200

    result = response.json()

    assert result["returned_dishes"] > 0

    assert len(result["recommendations"]) <= 5


def test_vegetarian_restriction(client):

    headers = create_user(client)

    response = recommend(client, headers)

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    for dish in dishes:

        assert dish["veg_type"] == "veg"


def test_saved_peanut_allergy(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        allergens=[]
    )

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    for dish in dishes:

        assert "peanut" not in dish["allergens"]


def test_combined_allergens(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        allergens=["dairy"]
    )

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    for dish in dishes:

        assert "peanut" not in dish["allergens"]

        assert "dairy" not in dish["allergens"]


def test_jain_restriction(client):

    headers = create_user(
        client,
        diet="jain",
        city="Mumbai"
    )

    response = recommend(client, headers)

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    for dish in dishes:

        assert dish["veg_type"] == "veg"

        assert dish["jain_friendly"] is True


def test_city_restriction(client):

    headers = create_user(client)

    response = recommend(client, headers)

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    for dish in dishes:

        assert dish["city"].casefold() == "delhi"


def test_quantity_and_budget(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        budget=500,
        quantity=2
    )

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    for dish in dishes:

        assert dish["quantity"] == 2

        assert dish["total_price"] <= 500

        assert dish["total_price"] == pytest.approx(
            dish["price"] * 2
        )


def test_impossible_budget(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        budget=1
    )

    assert response.status_code == 200

    assert response.json()["recommendations"] == []


def test_invalid_quantity(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        quantity=0
    )

    assert response.status_code == 422


def test_evaluation_delivery_address(client):

    headers = create_user(client)

    response = client.get(
        "/api/addresses",
        headers=headers
    )

    assert response.status_code == 200

    addresses = response.json()

    assert len(addresses) >= 1

    assert any(
        address["is_default"]
        for address in addresses
    )


def test_delivery_estimates(client):

    headers = create_user(client)

    response = recommend(client, headers)

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    for dish in dishes:

        assert dish["delivery"] is not None

        assert dish["delivery"]["distance_km"] >= 0

        assert dish["delivery"]["delivery_minutes"] > 0


def test_delivery_time_filter(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        max_delivery_minutes=30
    )

    assert response.status_code == 200

    for dish in response.json()["recommendations"]:

        assert dish["delivery"] is not None

        assert dish["delivery"]["delivery_minutes"] <= 30


def test_impossible_delivery_time(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        max_delivery_minutes=1
    )

    assert response.status_code == 200

    assert response.json()["recommendations"] == []


def test_invalid_address(client):

    headers = create_user(client)

    response = recommend(
        client,
        headers,
        address_id="invalid-address"
    )

    assert response.status_code == 404


def test_cross_user_address_isolation(client):

    first_user = create_user(client)

    second_user = create_user(client)

    response = client.get(
        "/api/addresses",
        headers=first_user
    )

    assert response.status_code == 200

    address_id = response.json()[0]["id"]

    response = recommend(
        client,
        second_user,
        address_id=address_id
    )

    assert response.status_code == 404


def test_unauthorized_recommendation(client):

    response = client.post(
        "/api/recommendations",
        json={}
    )

    assert response.status_code == 401


def test_invalid_token(client):

    response = client.post(
        "/api/recommendations",
        headers={
            "Authorization": "Bearer invalid-token"
        },
        json={}
    )

    assert response.status_code == 401


def test_restaurant_description_not_exposed(client):

    headers = create_user(client)

    response = recommend(client, headers)

    assert response.status_code == 200

    dishes = response.json()["recommendations"]

    assert dishes

    for dish in dishes:

        assert "description" not in dish

        assert "restaurant_description" not in dish
