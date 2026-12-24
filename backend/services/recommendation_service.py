
from functools import lru_cache

from fastapi import HTTPException

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import (
    UserProfile,
    Address
)

from backend.engine.recommender import (
    RecommendationEngine
)

from backend.schemas.recommendation import (
    RecommendationRequest
)


@lru_cache(maxsize=1)
def get_recommendation_engine():

    return RecommendationEngine()


def get_delivery_address(
    db: Session,
    user_id: str,
    city: str,
    address_id: str | None = None
):

    if address_id is not None:

        address = db.scalar(
            select(Address).where(
                Address.id == address_id,
                Address.user_id == user_id
            )
        )

        if address is None:

            raise HTTPException(
                status_code=404,
                detail="Address not found."
            )

        if address.city.casefold() != city.casefold():

            raise HTTPException(
                status_code=400,
                detail="Address city does not match profile city."
            )

        return address

    return db.scalar(
        select(Address)
        .where(
            Address.user_id == user_id,
            Address.city == city,
            Address.is_default.is_(True)
        )
        .order_by(Address.id)
        .limit(1)
    )


def generate_recommendations(
    db: Session,
    user_id: str,
    request: RecommendationRequest
):

    profile = db.get(
        UserProfile,
        user_id
    )

    if profile is None:

        raise HTTPException(
            status_code=404,
            detail="User profile not found."
        )

    effective_budget = (
        request.budget
        if request.budget is not None
        else profile.budget
    )

    effective_allergens = sorted(
        {
            allergen.strip().casefold()

            for allergen in (
                (profile.allergens or [])
                + request.allergens
            )
        }
    )

    address = get_delivery_address(
        db=db,
        user_id=user_id,
        city=profile.city,
        address_id=request.address_id
    )

    user_lat = None
    user_lng = None

    if address is not None:

        user_lat = address.latitude
        user_lng = address.longitude

    if (
        request.max_delivery_minutes is not None
        and address is None
    ):

        raise HTTPException(
            status_code=400,
            detail="A delivery address is required for delivery-time filtering."
        )

    engine = get_recommendation_engine()

    try:

        results = engine.recommend(

            city=profile.city,

            diet=profile.diet,

            budget=effective_budget,

            allergens=effective_allergens,

            spice=request.spice,

            cuisine=request.cuisine,

            dish_name=request.dish_name,

            restaurant_id=request.restaurant_id,

            quantity=request.quantity,

            max_delivery_minutes=(
                request.max_delivery_minutes
            ),

            user_lat=user_lat,

            user_lng=user_lng,

            strict_spice=request.strict_spice,

            limit=request.limit
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    return results
