
from fastapi import APIRouter, Depends

from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.database.models import User

from backend.core.dependencies import (
    get_current_user
)

from backend.schemas.recommendation import (
    RecommendationRequest,
    RecommendationResponse
)

from backend.services.recommendation_service import (
    generate_recommendations
)


router = APIRouter(
    prefix="/api/recommendations",
    tags=["Recommendations"]
)


@router.post(
    "",
    response_model=RecommendationResponse
)
def recommend_food(

    request: RecommendationRequest,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    return generate_recommendations(

        db=db,

        user_id=current_user.id,

        request=request
    )
