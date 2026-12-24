
from fastapi import (
    APIRouter,
    Depends,
    status
)

from sqlalchemy.orm import Session

from backend.database.connection import get_db

from backend.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    TokenResponse
)

from backend.services.auth_service import (
    register_user,
    authenticate_user,
    generate_user_token
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED
)
def register(
    data: RegisterRequest,
    db: Session = Depends(get_db)
):

    user = register_user(db, data)

    return TokenResponse(
        token=generate_user_token(user)
    )


@router.post(
    "/login",
    response_model=TokenResponse
)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):

    user = authenticate_user(db, data)

    return TokenResponse(
        token=generate_user_token(user)
    )
