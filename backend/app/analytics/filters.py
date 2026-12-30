"""The one place that decides which jobs a filter keeps, for the dashboard and the job list."""

from collections.abc import Callable, Iterable, Mapping

from app.analytics.jobs import CountedJob
from app.core.errors import AppError
from app.ingestion.mapping import FIELD_BY_NAME

UNASSIGNED = "__unassigned__"  # a job without a salesperson
NONE = "__none__"  # any other blank value, such as a missing date


def month_of(job: CountedJob) -> str:
    return f"{job.job_date:%Y-%m}" if job.job_date else NONE


def _reader(name: str, blank: str = NONE) -> Callable[[CountedJob], str]:
    return lambda job: getattr(job, name) or blank


# Reads the value each filter compares. Rankings group by the same values, so the two always agree.
VALUE: dict[str, Callable[[CountedJob], str]] = {
    "month": month_of,
    "zone": _reader("zone"),
    "zone_code": _reader("zone_code"),
    "salesperson": _reader("salesperson", UNASSIGNED),
    "shipment_type": _reader("shipment_type"),
    "branch": _reader("branch"),
    "mode": _reader("mode"),
    "direction": _reader("direction"),
    "trade_lane": _reader("trade_lane"),
}
Selection = Mapping[str, list[str]]


def unavailable_filters(jobs: Iterable[CountedJob], available_fields: list[str]) -> dict[str, str]:
    """Filters this file has no data for, each with the reason."""
    reasons = {}
    for name in VALUE:
        if name == "zone_code":
            if not any(job.zone_code for job in jobs):
                reasons[name] = "The zones in this file have no codes."
        elif name != "month" and not FIELD_BY_NAME[name].required and name not in available_fields:
            reasons[name] = f"The file has no {FIELD_BY_NAME[name].label.lower()} column."
    return reasons


def check_selection(selection: Selection, unavailable: Mapping[str, str]) -> None:
    """Refuse a filter that can't work. Ignoring it would show figures for the wrong jobs."""
    for name in selection:
        if name in unavailable:
            message = f"This filter can't be used. {unavailable[name]}"
            raise AppError(422, "filter_unavailable", message, {"field": name})


def apply_filters(jobs: Iterable[CountedJob], selection: Selection) -> list[CountedJob]:
    """Values within one filter are "or". Different filters are "and"."""
    return [
        job
        for job in jobs
        if all(VALUE[name](job) in values for name, values in selection.items() if values)
    ]


def filter_options(jobs: Iterable[CountedJob], unavailable: Mapping[str, str]) -> dict[str, list]:
    """Every value in the whole dataset, with blanks last, so a choice never hides the others."""
    return {
        name: sorted({read(job) for job in jobs}, key=lambda v: (v in (NONE, UNASSIGNED), v))
        for name, read in VALUE.items()
        if name not in unavailable
    }
