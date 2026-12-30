"""Dashboard: every figure for the selected filters, and the jobs behind any of them."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.access.checks import require_permission
from app.analytics.dashboard import build_dashboard, list_shipments
from app.analytics.schemas import Dashboard, DashboardQuery, ShipmentPage, ShipmentQuery
from app.auth.dependencies import CurrentUser
from app.core.database import Db
from app.reporting.batches import get_results

router = APIRouter(dependencies=[require_permission("dashboard.view")])


@router.get("/dashboard")
def dashboard(user: CurrentUser, db: Db, query: Annotated[DashboardQuery, Query()]) -> Dashboard:
    return build_dashboard(db, get_results(db, user, query.batch_id), query)


@router.get("/shipments")
def shipments(user: CurrentUser, db: Db, query: Annotated[ShipmentQuery, Query()]) -> ShipmentPage:
    return list_shipments(db, get_results(db, user, query.batch_id), query)
