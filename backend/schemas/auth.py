
from typing import Literal

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    field_validator
)


DietType = Literal[
    "veg",
    "jain",
    "eggetarian",
    "nonveg"
]

AllergenType = Literal[
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut"
]


SUPPORTED_CITIES = {
    "bengaluru": "Bengaluru",
    "chennai": "Chennai",
    "delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "mumbai": "Mumbai",
    "pune": "Pune"
}


def normalize_city(value: str) -> str:

    city = value.strip().lower()

    if city == "bangalore":
        city = "bengaluru"

    if city not in SUPPORTED_CITIES:
        raise ValueError("Unsupported delivery city.")

    return SUPPORTED_CITIES[city]


class RegisterRequest(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128
    )

    city: str

    diet: DietType = "nonveg"

    allergens: list[AllergenType] = Field(
        default_factory=list
    )

    budget: int = Field(
        default=500,
        ge=0,
        le=1000000
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value):
        return normalize_city(value)


class LoginRequest(BaseModel):

    email: EmailStr

    password: str = Field(
        min_length=1,
        max_length=128
    )


class TokenResponse(BaseModel):

    token: str

    token_type: str = "bearer"


class UserResponse(BaseModel):

    id: str

    email: str

    name: str | None

    city: str

    diet: DietType

    allergens: list[AllergenType]

    budget: int


class ProfileUpdateRequest(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    city: str | None = None

    diet: DietType | None = None

    allergens: list[AllergenType] | None = None

    budget: int | None = Field(
        default=None,
        ge=0,
        le=1000000
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value):

        if value is None:
            return None

        return normalize_city(value)
