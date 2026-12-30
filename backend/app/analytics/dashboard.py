"""Puts the dashboard and the job list together. Both start from the same filtered jobs."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy.orm import Session

from app.analytics.filters import (
    NONE,
    UNASSIGNED,
    VALUE,
    Selection,
    apply_filters,
    check_selection,
    filter_options,
    month_of,
    unavailable_filters,
)
from app.analytics.jobs import CountedJob, load_jobs
from app.analytics.metrics import (
    EXCEPTIONS,
    Money,
    fill_missing_months,
    find_exceptions,
    group_jobs,
    latest_date,
    month_before,
    payment_days,
    points,
    summarize_jobs,
)
from app.analytics.schemas import (
    Change,
    Dashboard,
    DashboardQuery,
    ExceptionOut,
    Filters,
    GroupOut,
    Kpis,
    PaymentDaysOut,
    Ranking,
    ShipmentOut,
    ShipmentPage,
    ShipmentQuery,
    UnavailableFilter,
    ZoneOut,
)
from app.core.errors import AppError
from app.models import UploadBatch
from app.reporting.batches import named, summarize


def selection_of(query: DashboardQuery) -> dict[str, list[str]]:
    return {name: values for name in VALUE if (values := getattr(query, name))}


def missing(batch: UploadBatch, *needed: str) -> list[str]:
    return [name for name in needed if name not in batch.available_fields]


def build_dashboard(db: Session, batch: UploadBatch, query: DashboardQuery) -> Dashboard:
    every_job = load_jobs(db, batch)
    selection = selection_of(query)
    unavailable = unavailable_filters(every_job, batch.available_fields)
    check_selection(selection, unavailable)
    jobs = apply_filters(every_job, selection)
    overall = summarize_jobs(jobs)
    as_of = latest_date(every_job)
    return Dashboard(
        batch=summarize(batch),
        as_of=as_of,
        filters=Filters(
            applied=selection,
            options=filter_options(every_job, unavailable),
            unavailable=[UnavailableFilter(field=f, reason=r) for f, r in unavailable.items()],
        ),
        kpis=Kpis(
            **vars(overall),
            avg_payment_days=average_payment_days(batch, jobs),
            change_from_previous_month=change_from_previous_month(every_job, selection, overall),
        ),
        by_zone=rank_zones(jobs, overall, has_codes="zone_code" not in unavailable),
        by_branch=rank(batch, jobs, "branch", overall),
        by_salesperson=rank(batch, jobs, "salesperson", overall),
        by_trade_lane=rank(batch, jobs, "trade_lane", overall),
        by_month=list_months(jobs, overall, is_filtered="month" in selection),
        exceptions=[check_exception(batch, jobs, key, as_of) for key in EXCEPTIONS],
    )


def rank(
    batch: UploadBatch, jobs: Sequence[CountedJob], name: str, overall: Money
) -> Ranking[GroupOut]:
    needed = () if name == "salesperson" else (name,)
    if gone := missing(batch, *needed):
        return Ranking(status="unavailable", missing_fields=named(gone), rows=[], blank=None)
    groups = group_jobs(jobs, name, overall)
    blank = groups.pop(UNASSIGNED if name == "salesperson" else NONE, None)
    return Ranking(
        status="available",
        missing_fields=[],
        rows=[GroupOut(**vars(group)) for group in groups.values()],
        blank=GroupOut(**vars(blank)) if blank else None,
    )


def rank_zones(jobs: Sequence[CountedJob], overall: Money, *, has_codes: bool) -> Ranking[ZoneOut]:
    def with_codes(group) -> ZoneOut:
        inside = apply_filters(jobs, {"zone": [group.key]}) if has_codes else []
        codes = group_jobs(inside, "zone_code", overall).values()
        return ZoneOut(**vars(group), codes=[GroupOut(**vars(code)) for code in codes])

    groups = {key: with_codes(g) for key, g in group_jobs(jobs, "zone", overall).items()}
    blank = groups.pop(NONE, None)
    return Ranking(status="available", missing_fields=[], rows=list(groups.values()), blank=blank)


def list_months(
    jobs: Sequence[CountedJob], overall: Money, *, is_filtered: bool
) -> Ranking[GroupOut]:
    groups = group_jobs(jobs, "month", overall)
    blank = groups.pop(NONE, None)
    # When some months are filtered out, a month between them is hidden, not empty.
    months = (
        [groups[key] for key in sorted(groups)]
        if is_filtered
        else fill_missing_months(groups, overall)
    )
    return Ranking(
        status="available",
        missing_fields=[],
        rows=[GroupOut(**vars(group)) for group in months],
        blank=GroupOut(**vars(blank)) if blank else None,
    )


def average_payment_days(batch: UploadBatch, jobs: Sequence[CountedJob]) -> PaymentDaysOut:
    if gone := missing(batch, "invoice_date", "payment_date"):
        return PaymentDaysOut(
            status="unavailable", value=None, paid_jobs=None, missing_fields=named(gone)
        )
    days = payment_days(jobs)
    return PaymentDaysOut(
        status="available", value=days.average, paid_jobs=days.paid_jobs, missing_fields=[]
    )


def change_from_previous_month(
    every_job: Sequence[CountedJob], selection: Selection, current: Money
) -> Change | None:
    """Only when exactly one month is selected and the month before it is in the file."""
    months = selection.get("month", [])
    if len(set(months)) != 1 or months[0] == NONE:
        return None
    before = month_before(months[0])
    if not any(month_of(job) == before for job in every_job):
        return None
    earlier = summarize_jobs(apply_filters(every_job, {**selection, "month": [before]}))
    return Change(
        month=before,
        jobs=current.jobs - earlier.jobs,
        revenue_paise=current.revenue_paise - earlier.revenue_paise,
        gp_paise=current.gp_paise - earlier.gp_paise,
        gp_pct=points(current.gp_pct, earlier.gp_pct),
    )


def check_exception(
    batch: UploadBatch, jobs: Sequence[CountedJob], key: str, as_of: date | None
) -> ExceptionOut:
    if gone := missing(batch, *EXCEPTIONS[key].needs):
        return ExceptionOut(
            key=key, status="unavailable", count=None, unclear=None, missing_fields=named(gone)
        )
    found, unclear = find_exceptions(jobs, key, as_of)
    return ExceptionOut(
        key=key, status="checked", count=len(found), unclear=unclear, missing_fields=[]
    )


def list_shipments(db: Session, batch: UploadBatch, query: ShipmentQuery) -> ShipmentPage:
    every_job = load_jobs(db, batch)
    selection = selection_of(query)
    check_selection(selection, unavailable_filters(every_job, batch.available_fields))
    jobs = apply_filters(every_job, selection)
    if query.exception:
        if gone := missing(batch, *EXCEPTIONS[query.exception].needs):
            labels = " or ".join(field.label.lower() for field in named(gone))
            message = f"This can't be checked. The file has no {labels} column."
            raise AppError(422, "exception_unavailable", message, {"fields": gone})
        jobs, _ = find_exceptions(jobs, query.exception, latest_date(every_job))

    copied = [name for name in ShipmentOut.model_fields if name != "gp_pct"]
    rows = [
        ShipmentOut(
            **{name: getattr(job, name) for name in copied}, gp_pct=summarize_jobs([job]).gp_pct
        )
        for job in jobs
    ]
    column = query.sort.removeprefix("-")
    known = [row for row in rows if getattr(row, column) is not None]
    known.sort(key=lambda row: getattr(row, column), reverse=query.sort.startswith("-"))
    ordered = known + [row for row in rows if getattr(row, column) is None]
    start = (query.page - 1) * query.page_size
    return ShipmentPage(
        totals=vars(summarize_jobs(jobs)),
        available_fields=batch.available_fields,
        page=query.page,
        page_size=query.page_size,
        rows=ordered[start : start + query.page_size],
    )
