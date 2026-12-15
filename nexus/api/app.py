"""FastAPI application. Phase 0 exposes only the unauthenticated minimal health route.

Every other /v1 route requires device authentication, which arrives with pairing in
Phase 5; none may be added here before that exists.
"""

from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, Response
from pydantic import BaseModel
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from nexus import __version__


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    database: Literal["ok", "unavailable"]


def create_app(engine: Engine) -> FastAPI:
    app = FastAPI(title="Nexus AI Coordinator", version=__version__, docs_url=None, redoc_url=None)

    @app.get("/v1/health", response_model=HealthResponse, tags=["health"])
    def health(response: Response) -> HealthResponse:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            response.status_code = 503
            return HealthResponse(status="degraded", version=__version__, database="unavailable")
        return HealthResponse(status="ok", version=__version__, database="ok")

    return app
