"""FastAPI application factory (the Spring Boot application class)."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from reflex_common import __version__

from .config import Settings, get_settings, set_settings
from .controllers import ROUTERS
from .database import Database
from .errors import ReflexError
from .security.jwt_tokens import JwtService
from .services import TaskService

log = logging.getLogger("reflex.server")


def init_database(settings: Settings) -> Database:
    db = Database(settings.database_url, echo=settings.sql_echo)
    db.create_all()
    session = db.SessionLocal()
    try:
        TaskService(session).seed_defaults()
    finally:
        session.close()
    return db


def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is not None:
        set_settings(settings)
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        log.info("Reflex server ready (database: %s)", settings.database_url.split("@")[-1])
        yield
        app.state.database.engine.dispose()

    app = FastAPI(
        title="Reflex API",
        version=__version__,
        description="Stores reaction-training sessions and returns reports, history and comparisons. "
                    "Reaction times are measured on the client only.",
        lifespan=lifespan,
    )
    app.state.jwt = JwtService(settings)
    # Create tables and seed task/difficulty rows before the first request.
    app.state.database = init_database(settings)

    if settings.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                           allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(ReflexError)
    async def _domain_error(_: Request, exc: ReflexError):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message}, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        msgs = []
        for e in exc.errors():
            loc = ".".join(str(p) for p in e.get("loc", []) if p != "body")
            msgs.append(f"{loc}: {e.get('msg')}" if loc else e.get("msg"))
        return JSONResponse(status_code=422,
                            content=jsonable_encoder({"detail": "; ".join(msgs), "errors": exc.errors()}))

    for router in ROUTERS:
        app.include_router(router)
    return app
