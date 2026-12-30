"""Builds the FastAPI application."""

from fastapi import APIRouter, FastAPI

from app.api import health
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import register_middleware
from app.core.settings import get_settings


def create_app() -> FastAPI:
    configure_logging()
    show_docs = not get_settings().is_production
    app = FastAPI(
        title="SAR Logistics",
        docs_url="/docs" if show_docs else None,
        redoc_url="/redoc" if show_docs else None,
        openapi_url="/openapi.json" if show_docs else None,
    )
    register_error_handlers(app)
    register_middleware(app)

    public = APIRouter(prefix="/api")
    public.include_router(health.router)
    app.include_router(public)
    return app


app = create_app()
