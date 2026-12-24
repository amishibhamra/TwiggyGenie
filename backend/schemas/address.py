
from pydantic import (
    BaseModel,
    Field,
    field_validator,
    ConfigDict
)

from backend.schemas.auth import normalize_city


class AddressCreate(BaseModel):

    label: str = Field(
        default="Home",
        min_length=1,
        max_length=50
    )

    address: str = Field(
        min_length=5,
        max_length=500
    )

    city: str

    latitude: float = Field(
        ge=-90,
        le=90
    )

    longitude: float = Field(
        ge=-180,
        le=180
    )

    is_default: bool = False

    @field_validator("city")
    @classmethod
    def validate_city(cls, value):

        return normalize_city(value)


class AddressResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: str

    label: str

    address: str

    city: str

    latitude: float

    longitude: float

    is_default: bool
