
from pydantic import BaseModel, ConfigDict


class RestaurantResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    lat: float
    lng: float
    is_open: bool
    price_band: int


class DishResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: float
    prep_minutes: int
    rating: float
