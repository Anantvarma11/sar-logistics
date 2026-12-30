"""What the dashboard endpoints accept and return. Money is always whole paise."""

import uuid
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.reporting.schemas import BatchSummary, NamedField

Value = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Values = Annotated[list[Value], Field(max_length=100)]
Month = Annotated[str, StringConstraints(pattern=r"^(\d{4}-(0[1-9]|1[0-2])|__none__)$")]
ExceptionKey = Literal[
    "negative_margin", "unpaid_over_60_days", "delivered_no_invoice",
    "no_salesperson", "no_customer", "missing_financials",
]  # fmt: skip
Status = Literal["available", "unavailable"]


class DashboardQuery(BaseModel):
    """Each filter may repeat. An unknown parameter is an error, so a typo is never ignored."""

    model_config = ConfigDict(extra="forbid")

    batch_id: uuid.UUID
    month: Annotated[list[Month], Field(max_length=100)] = []
    zone: Values = []
    zone_code: Values = []
    salesperson: Values = []
    shipment_type: Values = []
    branch: Values = []
    mode: Values = []
    direction: Values = []
    trade_lane: Values = []


class ShipmentQuery(DashboardQuery):
    exception: ExceptionKey | None = None
    sort: Literal[
        "job_date", "-job_date", "revenue_paise", "-revenue_paise",
        "gp_paise", "-gp_paise", "gp_pct", "-gp_pct",
    ] = "-revenue_paise"  # fmt: skip
    page: Annotated[int, Field(ge=1, le=5000)] = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 25


class MoneyOut(BaseModel):
    jobs: int
    revenue_paise: int
    cost_paise: int
    gp_paise: int
    gp_pct: float | None
    jobs_missing_financials: int


class GroupOut(MoneyOut):
    key: str
    revenue_share_pct: float | None
    gp_share_pct: float | None
    gp_pct_vs_overall: float | None


class ZoneOut(GroupOut):
    codes: list[GroupOut]


class Ranking[T: GroupOut](BaseModel):
    status: Status
    missing_fields: list[NamedField]
    rows: list[T]
    blank: T | None  # jobs without a value, such as no salesperson. Shown apart, never ranked.


class PaymentDaysOut(BaseModel):
    status: Status
    value: float | None
    paid_jobs: int | None
    missing_fields: list[NamedField]


class Change(BaseModel):
    """The selected month minus the month before it, with the same other filters."""

    month: str
    jobs: int
    revenue_paise: int
    gp_paise: int
    gp_pct: float | None


class Kpis(MoneyOut):
    avg_payment_days: PaymentDaysOut
    change_from_previous_month: Change | None


class ExceptionOut(BaseModel):
    key: ExceptionKey
    status: Literal["checked", "unavailable"]
    count: int | None
    unclear: int | None  # jobs with a date that is there but can't be read
    missing_fields: list[NamedField]


class UnavailableFilter(BaseModel):
    field: str
    reason: str


class Filters(BaseModel):
    applied: dict[str, list[str]]
    options: dict[str, list[str]]
    unavailable: list[UnavailableFilter]


class Dashboard(BaseModel):
    batch: BatchSummary
    as_of: date | None
    filters: Filters
    kpis: Kpis
    by_zone: Ranking[ZoneOut]
    by_branch: Ranking[GroupOut]
    by_salesperson: Ranking[GroupOut]
    by_trade_lane: Ranking[GroupOut]
    by_month: Ranking[GroupOut]
    exceptions: list[ExceptionOut]


class ShipmentOut(BaseModel):
    row_number: int
    job_no: str | None
    job_date: date | None
    zone: str | None
    zone_code: str | None
    branch: str | None
    salesperson: str | None
    customer: str | None
    trade_lane: str | None
    revenue_paise: int | None
    cost_paise: int | None
    gp_paise: int | None
    gp_pct: float | None
    invoice_date: date | None
    payment_date: date | None
    status: str | None


class ShipmentPage(BaseModel):
    totals: MoneyOut
    available_fields: list[str]
    page: int
    page_size: int
    rows: list[ShipmentOut]
