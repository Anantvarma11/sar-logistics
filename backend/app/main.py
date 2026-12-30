"""Builds the FastAPI application."""

from fastapi import APIRouter, Depends, FastAPI

from app.api import (
    access,
    auth,
    batches,
    dashboard,
    enquiries,
    health,
    home,
    notices,
    org,
    profile,
    projects,
    requests,
    reviews,
    security,
    support,
)
from app.auth.dependencies import require_user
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
    public.include_router(auth.public_router)
    app.include_router(public)

    # Every other router belongs here, so a new endpoint is private unless someone exempts it.
    private = APIRouter(prefix="/api", dependencies=[Depends(require_user)])
    private.include_router(auth.router)
    private.include_router(access.router)
    private.include_router(requests.router)
    private.include_router(reviews.router)
    private.include_router(security.router)
    private.include_router(notices.router)
    private.include_router(profile.router)
    private.include_router(support.router)
    private.include_router(org.router)
    private.include_router(projects.router)
    private.include_router(batches.router)
    private.include_router(dashboard.router)
    private.include_router(enquiries.router)
    private.include_router(home.router)
    app.include_router(private)
    return app


app = create_app()
