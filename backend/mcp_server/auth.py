from anyio import to_thread

from mcp.server.auth.provider import (
    AccessToken,
    TokenVerifier
)

from backend.core.security import decode_access_token
from backend.database.connection import SessionLocal
from backend.database.models import User


class TwiggyTokenVerifier(TokenVerifier):

    async def verify_token(
        self,
        token: str
    ) -> AccessToken | None:
        return await to_thread.run_sync(
            self._verify_token,
            token
        )

    def _verify_token(
        self,
        token: str
    ) -> AccessToken | None:
        try:
            payload = decode_access_token(token)

            user_id = payload["sub"]
            expires_at = int(payload["exp"])

            if not isinstance(user_id, str):
                return None

        except (ValueError, KeyError, TypeError):
            return None

        with SessionLocal() as db:
            user = db.get(User, user_id)

            if user is None or not user.is_active:
                return None

        return AccessToken(
            token=token,
            client_id=user_id,
            subject=user_id,
            scopes=["twiggy:commerce"],
            expires_at=expires_at
        )