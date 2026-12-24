
from pydantic import (
    BaseModel,
    Field,
    field_validator,
    ConfigDict
)

from backend.schemas.auth import (
    DietType,
    AllergenType,
    normalize_city
)


class EvalTokenRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    diet: DietType

    allergens: list[AllergenType]

    city: str

    budget: int = Field(
        ge=0,
        le=1000000
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value):

        return normalize_city(value)


class EvalTokenResponse(BaseModel):

    token: str
