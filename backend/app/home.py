"""Home: a summary of the other pages, built only from the services those pages use.

Nothing is calculated a second time here, so a figure on Home can't differ from its page. Each
section reports its own status, so one that fails doesn't take the others with it.
"""

from collections.abc import Callable
from datetime import datetime
from functools import cached_property
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.analytics.dashboard import build_dashboard
from app.analytics.schemas import (
    Dashboard,
    DashboardQuery,
    ExceptionOut,
    GroupOut,
    Kpis,
    Ranking,
    ZoneOut,
)
from app.core.logging import log_event
from app.crm.schemas import CrmCounts, EnquiryList, EnquiryOut
from app.crm.service import list_enquiries
from app.models import UploadBatch, User
from app.reporting.batches import default_batch_id, get_results, list_batches, summarize
from app.reporting.corrections import load_corrections
from app.reporting.quality import group_issues, open_questions
from app.reporting.schemas import BatchSummary

URGENT_FOLLOW_UPS = 4
RECENT_BATCHES = 5
TOP_ZONES = 5

Priority = Literal["high", "medium", "low"]


class AttentionItem(BaseModel):
    """One line. The website turns `kind` into words and a link to exactly these records."""

    priority: Priority
    kind: Literal[
        "overdue", "held", "negative_margin",
        "due_today", "no_salesperson", "no_customer", "question",
        "corrections",
    ]  # fmt: skip
    count: int
    rule_code: str | None = None
    question: str | None = None


class Attention(BaseModel):
    checked_at: datetime
    items: list[AttentionItem]
    cannot_check: list[ExceptionOut]


class KpiSummary(BaseModel):
    kpis: Kpis
    rows_received: int
    quality_score_pct: float | None


class Overview(BaseModel):
    by_month: Ranking[GroupOut]
    by_zone: Ranking[ZoneOut]


class UrgentEnquiry(EnquiryOut):
    days_overdue: int  # 0 when it is due today or later


class CrmSnapshot(BaseModel):
    counts: CrmCounts
    urgent: list[UrgentEnquiry]  # open enquiries, the oldest follow-up first


class Section[T](BaseModel):
    """`empty` means there is no dataset yet. `error` never says why: the reason is in the log."""

    status: Literal["ready", "empty", "error"]
    data: T | None = None


class Home(BaseModel):
    dataset: Section[BatchSummary]
    kpis: Section[KpiSummary]
    attention: Section[Attention]
    crm: Section[CrmSnapshot]
    overview: Section[Overview]
    activity: Section[list[BatchSummary]]


class HomeBuilder:
    """Loads each source once, however many sections use it."""

    def __init__(self, db: Session, user: User, now: datetime) -> None:
        self.db, self.user, self.now = db, user, now

    @cached_property
    def batch(self) -> UploadBatch | None:
        batch_id = default_batch_id(self.db)
        return get_results(self.db, self.user, batch_id) if batch_id else None

    @cached_property
    def dashboard(self) -> Dashboard | None:
        if self.batch is None:
            return None
        return build_dashboard(self.db, self.batch, DashboardQuery(batch_id=self.batch.id))

    @cached_property
    def enquiries(self) -> EnquiryList:
        return list_enquiries(self.db, self.user, self.now)

    def dataset(self) -> BatchSummary | None:
        return summarize(self.batch) if self.batch else None

    def kpis(self) -> KpiSummary | None:
        if self.dashboard is None:
            return None
        batch = self.dashboard.batch
        return KpiSummary(
            kpis=self.dashboard.kpis,
            rows_received=batch.rows_received,
            quality_score_pct=batch.quality_score_pct,
        )

    def attention(self) -> Attention:
        """The fixed priorities. A line with nothing in it is left out."""
        follow_ups = self.enquiries.counts.follow_ups
        exceptions = self.dashboard.exceptions if self.dashboard else []
        found = {item.key: item.count or 0 for item in exceptions}
        questions, corrections = [], 0
        if self.batch:
            issues = group_issues(self.db, self.batch)
            questions = [q for q in open_questions(self.db, self.batch, issues) if q.rule_code]
            corrections = load_corrections(self.db, self.batch).count
        lines: list[tuple[Priority, str, int]] = [
            ("high", "overdue", follow_ups["overdue"]),
            ("high", "held", self.batch.rows_held if self.batch else 0),
            ("high", "negative_margin", found.get("negative_margin", 0)),
            ("medium", "due_today", follow_ups["today"]),
            ("medium", "no_salesperson", found.get("no_salesperson", 0)),
            ("medium", "no_customer", found.get("no_customer", 0)),
        ]
        items = [AttentionItem(priority=p, kind=kind, count=count) for p, kind, count in lines]
        for q in questions:
            line = AttentionItem(priority="medium", kind="question", count=q.count)
            items.append(line.model_copy(update={"rule_code": q.rule_code, "question": q.question}))
        items.append(AttentionItem(priority="low", kind="corrections", count=corrections))
        return Attention(
            checked_at=self.now,
            items=[item for item in items if item.count],
            cannot_check=[item for item in exceptions if item.status == "unavailable"],
        )

    def crm(self) -> CrmSnapshot:
        today = self.enquiries.today
        still_open = [enquiry for enquiry in self.enquiries.enquiries if enquiry.follow_up]
        urgent = [
            UrgentEnquiry(**vars(e), days_overdue=max((today - e.follow_up_date).days, 0))
            for e in still_open[:URGENT_FOLLOW_UPS]
        ]
        return CrmSnapshot(counts=self.enquiries.counts, urgent=urgent)

    def overview(self) -> Overview | None:
        if self.dashboard is None:
            return None
        zones = self.dashboard.by_zone
        return Overview(
            by_month=self.dashboard.by_month,
            by_zone=zones.model_copy(update={"rows": zones.rows[:TOP_ZONES]}),
        )

    def activity(self) -> list[BatchSummary]:
        return [summarize(b) for b in list_batches(self.db, self.user)[:RECENT_BATCHES]]


def build_home(db: Session, user: User, now: datetime) -> Home:
    builder = HomeBuilder(db, user, now)

    def section(name: str, build: Callable[[], object]) -> dict[str, object]:
        try:
            data = build()
        except Exception as exc:
            # A failed query leaves the transaction unusable for the sections after it.
            db.rollback()
            log_event("home_section_failed", section=name, error_type=type(exc).__name__)
            return {"status": "error"}
        return {"status": "empty" if data is None else "ready", "data": data}

    return Home(**{name: section(name, getattr(builder, name)) for name in Home.model_fields})
