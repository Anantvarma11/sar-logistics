"""Calculations on a list of jobs. Nothing here touches the database, so each is easy to test."""

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.analytics.filters import NONE, UNASSIGNED, VALUE
from app.analytics.jobs import CountedJob
from app.reporting.batches import percent

UNPAID_AFTER_DAYS = 60
LONGEST_CHART_YEARS = 3


@dataclass(frozen=True)
class Money:
    jobs: int
    revenue_paise: int
    cost_paise: int
    gp_paise: int
    gp_pct: float | None
    jobs_missing_financials: int


def summarize_jobs(jobs: Sequence[CountedJob]) -> Money:
    """GP % is total GP over total revenue, for jobs with both amounts. It is never an average."""
    complete = [job for job in jobs if job.gp_paise is not None]
    gp = sum(job.gp_paise for job in complete)
    return Money(
        jobs=len(jobs),
        revenue_paise=sum(job.revenue_paise or 0 for job in jobs),
        cost_paise=sum(job.cost_paise or 0 for job in jobs),
        gp_paise=gp,
        gp_pct=percent(gp, sum(job.revenue_paise for job in complete), "0.01"),
        jobs_missing_financials=len(jobs) - len(complete),
    )


def points(first: float | None, second: float | None) -> float | None:
    """The difference between two percentages, from the rounded values that are on screen."""
    if first is None or second is None:
        return None
    return float(Decimal(str(first)) - Decimal(str(second)))


@dataclass(frozen=True)
class Group(Money):
    key: str  # also the filter value that selects exactly these jobs
    revenue_share_pct: float | None
    gp_share_pct: float | None
    gp_pct_vs_overall: float | None  # percentage points


def group_jobs(jobs: Sequence[CountedJob], name: str, overall: Money) -> dict[str, Group]:
    """One group for each value, largest revenue first."""
    found = defaultdict(list)
    for job in jobs:
        found[VALUE[name](job)].append(job)
    groups = [make_group(key, members, overall) for key, members in found.items()]
    groups.sort(key=lambda group: (-group.revenue_paise, group.key))
    return {group.key: group for group in groups}


def make_group(key: str, jobs: Sequence[CountedJob], overall: Money) -> Group:
    money = summarize_jobs(jobs)

    def share(part: int, whole: int) -> float | None:
        return percent(part, whole, "0.1") if whole > 0 else None

    return Group(
        **vars(money),
        key=key,
        revenue_share_pct=share(money.revenue_paise, overall.revenue_paise),
        gp_share_pct=share(money.gp_paise, overall.gp_paise),
        gp_pct_vs_overall=points(money.gp_pct, overall.gp_pct),
    )


def month_before(month: str) -> str:
    year, number = map(int, month.split("-"))
    return f"{year - 1}-12" if number == 1 else f"{year}-{number - 1:02}"


def fill_missing_months(groups: dict[str, Group], overall: Money) -> list[Group]:
    """Months in order. One without jobs is a real 0, and leaving it out would hide the gap."""
    months = sorted(key for key in groups if key != NONE)
    if not months:
        return []
    if int(months[-1][:4]) - int(months[0][:4]) > LONGEST_CHART_YEARS:
        return [groups[month] for month in months]  # one mistyped year would add hundreds of months
    month, result = months[-1], []
    while month >= months[0]:
        result.append(groups.get(month) or make_group(month, [], overall))
        month = month_before(month)
    return result[::-1]


@dataclass(frozen=True)
class PaymentDays:
    paid_jobs: int
    average: float | None


def payment_days(jobs: Iterable[CountedJob]) -> PaymentDays:
    """From invoice to payment, for paid jobs. A payment before its invoice (R16) is left out."""
    waits = [
        (job.payment_date - job.invoice_date).days
        for job in jobs
        if job.invoice_date and job.payment_date and job.payment_date >= job.invoice_date
    ]
    if not waits:
        return PaymentDays(0, None)
    average = (Decimal(sum(waits)) / len(waits)).quantize(Decimal("0.1"), ROUND_HALF_UP)
    return PaymentDays(len(waits), float(average))


def latest_date(jobs: Iterable[CountedJob]) -> date | None:
    """The as-of date: how old an unpaid invoice is depends on the file, not on today."""
    dates = [d for job in jobs for d in (job.job_date, job.invoice_date, job.payment_date) if d]
    return max(dates, default=None)


@dataclass(frozen=True)
class ExceptionRule:
    needs: tuple[str, ...]  # optional columns, without which the rule can't run
    applies: Callable[[CountedJob, date | None], bool]


def _unpaid(job: CountedJob, as_of: date | None) -> bool:
    if not job.invoice_date or job.payment_date or not as_of:
        return False
    return (as_of - job.invoice_date).days > UNPAID_AFTER_DAYS


def _delivered_without_invoice(job: CountedJob, as_of: date | None) -> bool:
    return (job.status or "").casefold() == "delivered" and not job.invoice_date


EXCEPTIONS = {
    "negative_margin": ExceptionRule((), lambda job, _: (job.gp_paise or 0) < 0),
    "unpaid_over_60_days": ExceptionRule(("invoice_date", "payment_date"), _unpaid),
    "delivered_no_invoice": ExceptionRule(("status", "invoice_date"), _delivered_without_invoice),
    "no_salesperson": ExceptionRule((), lambda job, _: VALUE["salesperson"](job) == UNASSIGNED),
    "no_customer": ExceptionRule((), lambda job, _: job.customer is None),
    "missing_financials": ExceptionRule((), lambda job, _: job.gp_paise is None),
}


def find_exceptions(
    jobs: Iterable[CountedJob], key: str, as_of: date | None
) -> tuple[list[CountedJob], int]:
    """The jobs the rule found, and how many it can't judge because a date it needs is unreadable.

    A date that is there but can't be read doesn't mean "not invoiced" or "not paid".
    """
    rule = EXCEPTIONS[key]
    readable, unclear = [], 0
    for job in jobs:
        if job.unreadable.intersection(rule.needs):
            unclear += 1
        else:
            readable.append(job)
    return [job for job in readable if rule.applies(job, as_of)], unclear
