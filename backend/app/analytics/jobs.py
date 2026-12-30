"""Loads the counted jobs of a dataset once. Every dashboard figure comes from this one list."""

from collections import defaultdict
from dataclasses import dataclass, fields
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DataIssue, RawRecord, Shipment, UploadBatch


@dataclass(frozen=True)
class CountedJob:
    """One accepted job. Every name except the last two is a column of the shipments table."""

    job_no: str | None = None
    job_date: date | None = None
    zone: str | None = None
    zone_code: str | None = None
    branch: str | None = None
    salesperson: str | None = None
    customer: str | None = None
    trade_lane: str | None = None
    mode: str | None = None
    direction: str | None = None
    shipment_type: str | None = None
    revenue_paise: int | None = None
    cost_paise: int | None = None
    gp_paise: int | None = None
    invoice_date: date | None = None
    payment_date: date | None = None
    status: str | None = None
    row_number: int = 0
    unreadable: frozenset[str] = frozenset()  # date cells that hold something we could not read


COLUMNS = [f.name for f in fields(CountedJob)][:-2]


def load_jobs(db: Session, batch: UploadBatch) -> list[CountedJob]:
    unreadable = defaultdict(set)
    for record_id, field in db.execute(
        select(DataIssue.raw_record_id, DataIssue.field).where(
            DataIssue.batch_id == batch.id,
            DataIssue.rule_code == "R15",
            DataIssue.field.in_(("invoice_date", "payment_date")),
        )
    ):
        unreadable[record_id].add(field)
    rows = db.execute(
        select(RawRecord.id, *(getattr(Shipment, name) for name in COLUMNS), RawRecord.row_number)
        .join(RawRecord, RawRecord.id == Shipment.raw_record_id)
        .where(Shipment.batch_id == batch.id, Shipment.row_status == "accepted")
        .order_by(RawRecord.row_number)
    )
    return [CountedJob(*values, frozenset(unreadable[id_])) for id_, *values in rows]
