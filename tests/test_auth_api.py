
from uuid import uuid4

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.main import app

from backend.database.connection import get_db
from backend.database.models import User


@pytest.fixture
def client(tmp_path):

    database_path = tmp_path / "test.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False
        }
    )

    User.metadata.create_all(engine)

    TestingSession = sessionmaker(
        bind=engine
    )

    def override_get_db():

        db = TestingSession()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:

        with TestClient(app) as test_client:

            yield test_client

    finally:

        app.dependency_overrides.pop(
            get_db,
            None
        )

        engine.dispose()


def register_account(client):

    data = {
        "name": "Automated Test User",
        "email": f"test-{uuid4().hex}@example.com",
        "password": "TestPassword123!",
        "city": "Delhi",
        "diet": "veg",
        "allergens": ["peanut"],
        "budget": 500
    }

    response = client.post(
        "/api/auth/register",
        json=data
    )

    assert response.status_code == 201

    token = response.json()["token"]

    return data, token


def auth_headers(token):

    return {
        "Authorization": f"Bearer {token}"
    }


def evaluation_user(client, **changes):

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

    assert set(response.json()) == {"token"}

    return response.json()["token"]


def test_registration(client):

    data, token = register_account(client)

    assert token


def test_duplicate_registration(client):

    data, token = register_account(client)

    response = client.post(
        "/api/auth/register",
        json=data
    )

    assert response.status_code == 409


def test_login_success(client):

    data, token = register_account(client)

    response = client.post(
        "/api/auth/login",
        json={
            "email": data["email"],
            "password": data["password"]
        }
    )

    assert response.status_code == 200

    assert response.json()["token"]


def test_wrong_password(client):

    data, token = register_account(client)

    response = client.post(
        "/api/auth/login",
        json={
            "email": data["email"],
            "password": "IncorrectPassword!"
        }
    )

    assert response.status_code == 401


def test_missing_token(client):

    response = client.get(
        "/api/profile/me"
    )

    assert response.status_code == 401


def test_invalid_token(client):

    response = client.get(
        "/api/profile/me",
        headers=auth_headers("invalid-token")
    )

    assert response.status_code == 401


def test_authenticated_profile(client):

    data, token = register_account(client)

    response = client.get(
        "/api/profile/me",
        headers=auth_headers(token)
    )

    assert response.status_code == 200

    profile = response.json()

    assert profile["email"] == data["email"]

    assert profile["diet"] == "veg"

    assert profile["allergens"] == ["peanut"]

    assert "password" not in profile

    assert "password_hash" not in profile


def test_profile_update(client):

    data, token = register_account(client)

    response = client.patch(
        "/api/profile/me",
        headers=auth_headers(token),
        json={
            "diet": "jain",
            "allergens": ["dairy", "peanut"],
            "budget": 350
        }
    )

    assert response.status_code == 200

    profile = client.get(
        "/api/profile/me",
        headers=auth_headers(token)
    ).json()

    assert profile["diet"] == "jain"

    assert profile["budget"] == 350

    assert set(profile["allergens"]) == {
        "dairy",
        "peanut"
    }


def test_invalid_budget(client):

    token = evaluation_user(client)

    response = client.patch(
        "/api/profile/me",
        headers=auth_headers(token),
        json={"budget": -100}
    )

    assert response.status_code == 422


def test_invalid_allergen(client):

    token = evaluation_user(client)

    response = client.patch(
        "/api/profile/me",
        headers=auth_headers(token),
        json={"allergens": ["unknown"]}
    )

    assert response.status_code == 422


def test_evaluation_token(client):

    token = evaluation_user(
        client,
        diet="jain",
        city="Mumbai",
        allergens=["dairy"],
        budget=300
    )

    response = client.get(
        "/api/profile/me",
        headers=auth_headers(token)
    )

    assert response.status_code == 200

    profile = response.json()

    assert profile["diet"] == "jain"

    assert profile["city"] == "Mumbai"

    assert profile["allergens"] == ["dairy"]

    assert profile["budget"] == 300


def test_fresh_evaluation_users(client):

    token_a = evaluation_user(client)

    token_b = evaluation_user(client)

    profile_a = client.get(
        "/api/profile/me",
        headers=auth_headers(token_a)
    ).json()

    profile_b = client.get(
        "/api/profile/me",
        headers=auth_headers(token_b)
    ).json()

    assert profile_a["id"] != profile_b["id"]

    assert token_a != token_b


def test_profile_isolation(client):

    token_a = evaluation_user(client)

    token_b = evaluation_user(client)

    response = client.patch(
        "/api/profile/me",
        headers=auth_headers(token_a),
        json={"budget": 200}
    )

    assert response.status_code == 200

    profile_b = client.get(
        "/api/profile/me",
        headers=auth_headers(token_b)
    ).json()

    assert profile_b["budget"] == 500


def test_address_creation(client):

    data, token = register_account(client)

    response = client.post(
        "/api/addresses",
        headers=auth_headers(token),
        json={
            "label": "Home",
            "address": "Sample Test Address, Delhi",
            "city": "Delhi",
            "latitude": 28.6139,
            "longitude": 77.2090,
            "is_default": True
        }
    )

    assert response.status_code == 201

    assert response.json()["is_default"] is True

    addresses = client.get(
        "/api/addresses",
        headers=auth_headers(token)
    )

    assert addresses.status_code == 200

    assert len(addresses.json()) == 1


def test_address_isolation(client):

    token_a = evaluation_user(client)

    token_b = evaluation_user(
        client,
        city="Mumbai"
    )

    addresses_a = client.get(
        "/api/addresses",
        headers=auth_headers(token_a)
    ).json()

    addresses_b = client.get(
        "/api/addresses",
        headers=auth_headers(token_b)
    ).json()

    assert len(addresses_a) == 1

    assert len(addresses_b) == 1

    assert addresses_a[0]["id"] != (
        addresses_b[0]["id"]
    )


def test_cross_user_address_deletion(client):

    token_a = evaluation_user(client)

    token_b = evaluation_user(client)

    addresses = client.get(
        "/api/addresses",
        headers=auth_headers(token_a)
    ).json()

    address_id = addresses[0]["id"]

    response = client.delete(
        f"/api/addresses/{address_id}",
        headers=auth_headers(token_b)
    )

    assert response.status_code == 404

    remaining = client.get(
        "/api/addresses",
        headers=auth_headers(token_a)
    ).json()

    assert len(remaining) == 1


def test_cross_user_default_address(client):

    token_a = evaluation_user(client)

    token_b = evaluation_user(client)

    addresses = client.get(
        "/api/addresses",
        headers=auth_headers(token_a)
    ).json()

    address_id = addresses[0]["id"]

    response = client.patch(
        f"/api/addresses/{address_id}/default",
        headers=auth_headers(token_b)
    )

    assert response.status_code == 404


def test_invalid_evaluation_request(client):

    response = client.post(
        "/api/eval/token",
        json={
            "diet": "invalid",
            "allergens": [],
            "city": "Delhi",
            "budget": 500
        }
    )

    assert response.status_code == 422
