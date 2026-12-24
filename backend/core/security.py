
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from pwdlib import PasswordHash
from jwt.exceptions import InvalidTokenError

from backend.core.config import settings


password_hasher = PasswordHash.recommended()


# Convert a password into a secure hash
def hash_password(password: str) -> str:

    return password_hasher.hash(password)


# Verify a password against its stored hash
def verify_password(
    password: str,
    stored_hash: str
) -> bool:

    return password_hasher.verify(
        password,
        stored_hash
    )


# Generate a signed access token
def create_access_token(user_id: str) -> str:

    now = datetime.now(timezone.utc)

    expiry = now + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expiry,
        "jti": str(uuid4()),
        "type": "access",
        "iss": "twiggy-genie",
        "aud": "twiggy-commerce"
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )

    return token


# Validate and decode an access token
def decode_access_token(token: str) -> dict:

    try:

        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer="twiggy-genie",
            audience="twiggy-commerce",
            options={
                "require": [
                    "sub",
                    "iat",
                    "exp",
                    "jti",
                    "type",
                    "iss",
                    "aud"
                ]
            }
        )

        if payload.get("type") != "access":
            raise ValueError("Invalid token type.")

        if not payload.get("sub"):
            raise ValueError("Missing user identity.")

        return payload

    except InvalidTokenError as error:

        raise ValueError(
            "Invalid or expired access token."
        ) from error
