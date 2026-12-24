
import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")


class Settings:

    APP_NAME = "Twiggy Genie"

    APP_ENV = os.getenv(
        "APP_ENV",
        "development"
    )

    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY",
        ""
    )

    JWT_ALGORITHM = os.getenv(
        "JWT_ALGORITHM",
        "HS256"
    )

    ACCESS_TOKEN_EXPIRE_MINUTES = int(
        os.getenv(
            "ACCESS_TOKEN_EXPIRE_MINUTES",
            "1440"
        )
    )


settings = Settings()


if len(settings.JWT_SECRET_KEY) < 32:
    raise RuntimeError(
        "JWT_SECRET_KEY must contain "
        "at least 32 characters."
    )

if settings.JWT_SECRET_KEY == "replace_with_secure_random_key":
    raise RuntimeError(
        "Replace the example JWT secret."
    )

if settings.JWT_ALGORITHM != "HS256":
    raise RuntimeError(
        "Unsupported JWT signing algorithm."
    )

if settings.ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise RuntimeError(
        "Token expiry must be positive."
    )
