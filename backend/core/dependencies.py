
from fastapi import (
    Depends,
    HTTPException,
    status
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import User

from backend.core.security import (
    decode_access_token
)


bearer_scheme = HTTPBearer(
    auto_error=False
)


def unauthorized():

    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing access token.",
        headers={
            "WWW-Authenticate": "Bearer"
        }
    )


def get_current_user(

    credentials: HTTPAuthorizationCredentials
    | None = Depends(bearer_scheme),

    db: Session = Depends(get_db)

) -> User:

    if credentials is None:
        raise unauthorized()

    try:

        payload = decode_access_token(
            credentials.credentials
        )

        user_id = payload["sub"]

    except (ValueError, KeyError):

        raise unauthorized()

    user = db.get(User, user_id)

    if user is None or not user.is_active:

        raise unauthorized()

    return user
