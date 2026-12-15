"""Issue and verify JWT access tokens."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from ..config import Settings
from ..errors import AuthenticationFailed


class JwtService:
    def __init__(self, settings: Settings):
        self._secret = settings.jwt_secret
        self._alg = settings.jwt_algorithm
        self.expire_minutes = settings.jwt_expire_minutes

    def issue(self, user_id: int, username: str) -> str:
        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(user_id),
            "username": username,
            "iat": now,
            "exp": now + timedelta(minutes=self.expire_minutes),
        }
        return jwt.encode(payload, self._secret, algorithm=self._alg)

    def verify(self, token: str) -> int:
        """Return the user id in a valid token, else raise AuthenticationFailed."""
        try:
            payload = jwt.decode(token, self._secret, algorithms=[self._alg])
            return int(payload["sub"])
        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed("Login expired, please log in again")
        except (jwt.InvalidTokenError, KeyError, ValueError):
            raise AuthenticationFailed("Invalid login token")
