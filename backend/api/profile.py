
from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.database.models import (
    User,
    UserProfile,
    Cart
)

from backend.core.dependencies import (
    get_current_user
)

from backend.schemas.auth import (
    UserResponse,
    ProfileUpdateRequest
)


router = APIRouter(
    prefix="/api/profile",
    tags=["User Profile"]
)


def get_user_profile(
    db: Session,
    user_id: str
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

    return profile


def build_user_response(
    user: User,
    profile: UserProfile
):

    return UserResponse(
        id=user.id,
        email=user.email,
        name=profile.name,
        city=profile.city,
        diet=profile.diet,
        allergens=profile.allergens,
        budget=profile.budget
    )


@router.get(
    "/me",
    response_model=UserResponse
)
def get_profile(

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    profile = get_user_profile(
        db,
        current_user.id
    )

    return build_user_response(
        current_user,
        profile
    )


@router.patch(
    "/me",
    response_model=UserResponse
)
def update_profile(

    data: ProfileUpdateRequest,

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)

):

    profile = get_user_profile(
        db,
        current_user.id
    )

    changes = data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if "allergens" in changes:

        changes["allergens"] = sorted(
            set(changes["allergens"])
        )

    try:

        for field, value in changes.items():

            setattr(profile, field, value)

        safety_fields = {
            "city",
            "diet",
            "allergens",
            "budget"
        }

        if safety_fields.intersection(changes):

            db.execute(
                update(Cart)
                .where(
                    Cart.user_id == current_user.id
                )
                .values(
                    version=Cart.version + 1
                )
            )

        db.commit()
        db.refresh(profile)

    except Exception:

        db.rollback()
        raise

    return build_user_response(
        current_user,
        profile
    )
