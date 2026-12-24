
from fastapi import HTTPException, status

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database.models import (
    User,
    UserProfile,
    Cart
)

from backend.core.security import (
    hash_password,
    verify_password,
    create_access_token
)

from backend.schemas.auth import (
    RegisterRequest,
    LoginRequest
)


# Used to reduce login timing differences
# for nonexistent user accounts.
DUMMY_PASSWORD_HASH = hash_password(
    "unused-placeholder-password"
)


def register_user(
    db: Session,
    data: RegisterRequest
):

    email = str(data.email).strip().lower()

    existing_user = db.scalar(
        select(User).where(
            User.email == email
        )
    )

    if existing_user is not None:

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered."
        )

    try:

        user = User(
            email=email,
            password_hash=hash_password(
                data.password
            ),
            is_active=True
        )

        db.add(user)
        db.flush()

        profile = UserProfile(
            user_id=user.id,
            name=data.name,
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

        db.add(profile)
        db.add(cart)

        db.commit()
        db.refresh(user)

    except IntegrityError as error:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account could not be created."
        ) from error

    except Exception:

        db.rollback()
        raise

    return user


def authenticate_user(
    db: Session,
    data: LoginRequest
):

    email = str(data.email).strip().lower()

    user = db.scalar(
        select(User).where(
            User.email == email
        )
    )

    stored_hash = (
        user.password_hash
        if user is not None
        else DUMMY_PASSWORD_HASH
    )

    password_valid = verify_password(
        data.password,
        stored_hash
    )

    if (
        user is None
        or not password_valid
        or not user.is_active
    ):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )

    return user


def generate_user_token(user: User):

    return create_access_token(user.id)
