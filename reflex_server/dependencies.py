"""Dependency wiring (what Spring's IoC container does in the Java design)."""
from __future__ import annotations

from typing import Iterator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .errors import AuthenticationFailed
from .models import User
from .security.jwt_tokens import JwtService
from .services import (AuthService, ComparisonService, HistoryService,
                       ReportService, SessionService, TaskService)

_bearer = HTTPBearer(auto_error=False)


def get_db(request: Request) -> Iterator[Session]:
    yield from request.app.state.database.session()


def get_jwt(request: Request) -> JwtService:
    return request.app.state.jwt


def get_auth_service(db: Session = Depends(get_db), jwt: JwtService = Depends(get_jwt)) -> AuthService:
    return AuthService(db, jwt)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    auth: AuthService = Depends(get_auth_service),
) -> User:
    """JwtFilter: every protected endpoint requires a valid bearer token."""
    if creds is None or creds.scheme.lower() != "bearer":
        raise AuthenticationFailed("Missing login token")
    return auth.current_user(creds.credentials)


def get_session_service(db: Session = Depends(get_db)) -> SessionService:
    return SessionService(db)


def get_report_service(db: Session = Depends(get_db)) -> ReportService:
    return ReportService(db)


def get_comparison_service(db: Session = Depends(get_db)) -> ComparisonService:
    return ComparisonService(db)


def get_history_service(db: Session = Depends(get_db)) -> HistoryService:
    return HistoryService(db)


def get_task_service(db: Session = Depends(get_db)) -> TaskService:
    return TaskService(db)
