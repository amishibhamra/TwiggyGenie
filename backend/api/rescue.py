from fastapi import APIRouter, Depends, Query

from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.database.models import User

from backend.core.dependencies import get_current_user

from backend.schemas.recommendation import RecommendationRequest

from backend.services.recommendation_service import (
    generate_recommendations
)


router = APIRouter(
    prefix="/api/rescue",
    tags=["Twiggy Rescue"]
)


@router.get("/offers")
def available_offers(
    limit: int = Query(default=20, ge=1, le=50),
    budget: int | None = Query(default=None, ge=1),
    quantity: int = Query(default=1, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    request = RecommendationRequest(
        limit=limit,
        budget=budget,
        quantity=quantity
    )

    results = generate_recommendations(
        db,
        current_user.id,
        request,
        rescue_only=True
    )

    return {
        **results,
        "inventory_type": "simulated",
        "offers": results["recommendations"]
    }
