from __future__ import annotations

import re

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from reflex_common.dtos import TokenResponse

from ..errors import AuthenticationFailed, Conflict, NotFound, ValidationFailed
from ..models import User
from ..repositories import UserRepository
from ..security.jwt_tokens import JwtService
from ..security.passwords import hash_password, verify_password
from .mappers import user_dto

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthService:
    def __init__(self, db: Session, jwt: JwtService):
        self.db = db
        self.users = UserRepository(db)
        self.jwt = jwt

    def register(self, username: str, password: str, email: str | None) -> TokenResponse:
        username = username.strip()
        email = (email or "").strip() or None
        if not _USERNAME_RE.match(username):
            raise ValidationFailed("Username must be 3-32 letters, digits, '_', '.' or '-'")
        if len(password) < 6:
            raise ValidationFailed("Password must have at least 6 characters")
        if email and not _EMAIL_RE.match(email):
            raise ValidationFailed("Email address is not valid")
        if self.users.find_by_username(username):
            raise Conflict("Username is already taken")
        if email and self.users.find_by_email(email):
            raise Conflict("Email is already registered")
        user = User(username=username, email=email, password_hash=hash_password(password))
        try:
            self.users.save(user)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Username or email is already registered")
        return self._token(user)

    def login(self, username: str, password: str) -> TokenResponse:
        user = self.users.find_by_username(username.strip())
        if user is None or not verify_password(password, user.password_hash):
            raise AuthenticationFailed("Wrong username or password")
        return self._token(user)

    def current_user(self, token: str) -> User:
        user_id = self.jwt.verify(token)
        user = self.users.find_by_id(user_id)
        if user is None:
            raise AuthenticationFailed("Account no longer exists")
        return user

    def get_user(self, user_id: int) -> User:
        user = self.users.find_by_id(user_id)
        if user is None:
            raise NotFound("User not found")
        return user

    def _token(self, user: User) -> TokenResponse:
        return TokenResponse(
            access_token=self.jwt.issue(user.id, user.username),
            expires_in=self.jwt.expire_minutes * 60,
            user=user_dto(user))
