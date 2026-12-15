"""Server settings, read from environment variables."""
from __future__ import annotations

import logging
import os
import secrets
from dataclasses import dataclass, field

log = logging.getLogger("reflex.server")


def _default_secret() -> str:
    value = os.getenv("REFLEX_JWT_SECRET")
    if value:
        return value
    log.warning("REFLEX_JWT_SECRET is not set; using a random secret "
                "(tokens become invalid when the server restarts).")
    return secrets.token_urlsafe(48)


@dataclass
class Settings:
    # SQLite by default; set e.g. postgresql+psycopg://user:pw@host/reflex
    # or mysql+pymysql://user:pw@host/reflex for production.
    database_url: str = field(default_factory=lambda: os.getenv("REFLEX_DATABASE_URL", "sqlite:///./reflex.db"))
    jwt_secret: str = field(default_factory=_default_secret)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = field(default_factory=lambda: int(os.getenv("REFLEX_JWT_EXPIRE_MINUTES", "1440")))
    cors_origins: list[str] = field(default_factory=lambda: [o for o in os.getenv("REFLEX_CORS_ORIGINS", "").split(",") if o])
    sql_echo: bool = field(default_factory=lambda: os.getenv("REFLEX_SQL_ECHO", "0") == "1")


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def set_settings(settings: Settings) -> None:
    """Used by tests and by create_app(settings=...)."""
    global _settings
    _settings = settings
