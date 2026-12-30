"""Home: three summaries from the same services as the full pages, so the figures always agree."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.analytics.dashboard import build_dashboard
from app.analytics.schemas import DashboardQuery, ExceptionOut, Kpis
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.crm.schemas import CrmCounts
from app.crm.service import list_enquiries
from app.reporting.batches import default_batch_id, get_results
from app.reporting.corrections import load_corrections
from app.reporting.schemas import BatchSummary

router = APIRouter()


class DatasetSummary(BaseModel):
    batch: BatchSummary
    corrections: int  # what the Data Hub lists under "Send to branches"
    kpis: Kpis
    exceptions: list[ExceptionOut]


class Home(BaseModel):
    dataset: DatasetSummary | None  # None until the shared dataset is loaded
    crm: CrmCounts


@router.get("/home")
def home(user: CurrentUser, db: Db, now: Now) -> Home:
    dataset = None
    if batch_id := default_batch_id(db):
        batch = get_results(db, user, batch_id)
        dashboard = build_dashboard(db, batch, DashboardQuery(batch_id=batch_id))
        dataset = DatasetSummary(
            batch=dashboard.batch,
            corrections=load_corrections(db, batch).count,
            kpis=dashboard.kpis,
            exceptions=dashboard.exceptions,
        )
    return Home(dataset=dataset, crm=list_enquiries(db, user, now).counts)
