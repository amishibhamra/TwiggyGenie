
import pytest
import jwt

from datetime import datetime, timedelta, timezone

from backend.core.config import settings

from backend.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)


def test_password_is_hashed():

    password = "ExamplePassword123!"

    hashed = hash_password(password)

    assert hashed != password
    assert hashed.startswith("$argon2id$")


def test_correct_password():

    hashed = hash_password("ExamplePassword123!")

    assert verify_password(
        "ExamplePassword123!",
        hashed
    )


def test_wrong_password():

    hashed = hash_password("ExamplePassword123!")

    assert not verify_password(
        "IncorrectPassword",
        hashed
    )


def test_unique_password_salts():

    first = hash_password("SamePassword123!")
    second = hash_password("SamePassword123!")

    assert first != second


def test_valid_access_token():

    token = create_access_token("user-001")

    payload = decode_access_token(token)

    assert payload["sub"] == "user-001"
    assert payload["type"] == "access"


def test_invalid_token():

    with pytest.raises(ValueError):

        decode_access_token("invalid-token")


def test_tampered_token():

    token = create_access_token("user-001")

    header, payload, signature = token.split(".")

    replacement = (
        "A" if signature[0] != "A" else "B"
    )

    tampered = (
        header + "." + payload + "."
        + replacement + signature[1:]
    )

    with pytest.raises(ValueError):

        decode_access_token(tampered)


def test_expired_token():

    now = datetime.now(timezone.utc)

    payload = {
        "sub": "user-001",
        "iat": now - timedelta(hours=2),
        "exp": now - timedelta(hours=1),
        "jti": "expired-test-token",
        "type": "access",
        "iss": "twiggy-genie",
        "aud": "twiggy-commerce"
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )

    with pytest.raises(ValueError):

        decode_access_token(token)


def test_unique_access_tokens():

    first = create_access_token("user-001")
    second = create_access_token("user-001")

    assert first != second


def test_user_identity_preserved():

    first = decode_access_token(
        create_access_token("user-001")
    )

    second = decode_access_token(
        create_access_token("user-002")
    )

    assert first["sub"] != second["sub"]
