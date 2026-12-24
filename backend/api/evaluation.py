
from uuid import uuid4
import secrets

from fastapi import (
    APIRouter,
    Depends
)

from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.database.models import (
    User,
    UserProfile,
    Cart,
    Address
)

from backend.core.security import (
    hash_password,
    create_access_token
)

from backend.core.locations import (
    CITY_COORDINATES
)

from backend.schemas.evaluation import (
    EvalTokenRequest,
    EvalTokenResponse
)


router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"]
)


@router.post(
    "/token",
    response_model=EvalTokenResponse
)
def create_evaluation_token(

    data: EvalTokenRequest,

    db: Session = Depends(get_db)

):

    unique_id = uuid4().hex

    latitude, longitude = (
        CITY_COORDINATES[data.city]
    )

    try:

        user = User(
            email=f"eval-{unique_id}@example.com",
            password_hash=hash_password(
                secrets.token_urlsafe(32)
            ),
            is_active=True
        )

        db.add(user)
        db.flush()

        profile = UserProfile(
            user_id=user.id,
            name="Evaluation User",
            city=data.city,
            diet=data.diet,
            allergens=sorted(
                set(data.allergens)
            ),
            budget=data.budget
        )

        cart = Cart(
            user_id=user.id
        )

        address = Address(
            user_id=user.id,
            label="Evaluation Address",
            address=f"Simulated city center, {data.city}",
            city=data.city,
            latitude=latitude,
            longitude=longitude,
            is_default=True
        )

        db.add_all([
            profile,
            cart,
            address
        ])

        token = create_access_token(user.id)

        db.commit()

        return EvalTokenResponse(
            token=token
        )

    except Exception:

        db.rollback()
        raise
