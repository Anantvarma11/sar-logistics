"""Turns raw rows into clean jobs, recording an issue for every value that was changed or lost."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal

from app.ingestion.mapping import FIELD_BY_NAME
from app.ingestion.read import BLANK, Cell, Row, Table
from app.normalization.dates import DateOrders, learn_date_orders, parse_date
from app.normalization.money import currency_code, is_plain_number, parse_money
from app.normalization.text import (
    clean_text,
    is_empty,
    parse_quantity,
    parse_zone,
    zone_as_written,
)
from app.validation.rules import Issue

RowStatus = Literal["accepted", "excluded", "held"]
DATE_FIELDS = ("job_date", "invoice_date", "payment_date")
MONEY_FIELDS = ("revenue", "cost", "gp_supplied")


@dataclass
class Job:
    row_number: int
    row_status: RowStatus = "accepted"
    job_no: str | None = None
    job_date: date | None = None
    zone: str | None = None
    zone_code: str | None = None
    city: str | None = None
    branch: str | None = None
    salesperson: str | None = None
    customer: str | None = None
    trade_lane: str | None = None
    origin: str | None = None
    destination: str | None = None
    mode: str | None = None
    direction: str | None = None
    shipment_type: str | None = None
    containers: Decimal | None = None
    currency: str | None = None
    revenue_paise: int | None = None
    cost_paise: int | None = None
    gp_paise: int | None = None
    gp_supplied_paise: int | None = None
    invoice_date: date | None = None
    payment_date: date | None = None
    status: str | None = None


@dataclass
class CleanFile:
    jobs: list[Job]
    issues: list[Issue] = field(default_factory=list)


def as_text(cell: Cell) -> str | None:
    if cell["t"] == "error":
        return "(Excel error)"
    if cell["t"] == "date":
        return cell["v"].removesuffix("T00:00:00")  # a date without a time
    return None if cell["v"] is None else str(cell["v"])


def paise_text(paise: int) -> str:
    return f"{Decimal(paise) / 100:.2f}"


def normalize(table: Table, mapping: dict[str, str], default_currency: str) -> CleanFile:
    """`default_currency` applies when no cell names one. The caller got it from the headings, or
    from the user, and it is never assumed here."""
    dated = [mapping[name] for name in DATE_FIELDS if name in mapping]
    orders = learn_date_orders(row.cells[heading] for row in table.rows for heading in dated)
    result = CleanFile([])
    for row in table.rows:
        _RowCleaner(row, table, mapping, default_currency, orders, result).run()
    return result


class _RowCleaner:
    def __init__(
        self,
        row: Row,
        table: Table,
        mapping: dict[str, str],
        default_currency: str,
        orders: DateOrders,
        result: CleanFile,
    ) -> None:
        self.row = row
        self.table = table
        self.mapping = mapping
        self.default_currency = default_currency
        self.orders = orders
        self.result = result
        self.job = Job(row.number)

    def run(self) -> None:
        self.clean_names()
        self.clean_zone()
        for name in DATE_FIELDS:
            self.clean_date(name)
        self.clean_money()
        self.result.jobs.append(self.job)

    def cell(self, name: str) -> Cell:
        return self.row.cells[self.mapping[name]] if name in self.mapping else BLANK

    def report(self, rule: str, name: str, clean: str | None = None, **more) -> None:
        self.result.issues.append(
            Issue(rule, self.row.number, name, as_text(self.cell(name)), clean, **more)
        )

    def report_missing(self, name: str) -> None:
        label = FIELD_BY_NAME[name].label
        self.report("R15", name, reason=f"{label} is missing.")

    def clean_names(self) -> None:
        for name in (
            "job_no", "branch", "salesperson", "customer", "trade_lane", "origin", "destination",
            "mode", "direction", "shipment_type", "status",
        ):  # fmt: skip
            setattr(self.job, name, clean_text(self.cell(name)))
        self.job.containers = parse_quantity(self.cell("containers"))
        if self.job.job_no is None:
            self.report_missing("job_no")
        if self.job.trade_lane is None and self.job.origin and self.job.destination:
            self.job.trade_lane = f"{self.job.origin}-{self.job.destination}"

    def clean_zone(self) -> None:
        text = clean_text(self.cell("zone"))
        zone = parse_zone(text)
        self.job.zone, self.job.zone_code, self.job.city = zone.name, zone.code, zone.city
        if text is None:
            self.report_missing("zone")
        elif zone_as_written(text) != zone.name:
            self.report("R05", "zone", f"{zone.code} - {zone.city}" if zone.code else zone.name)

    def clean_date(self, name: str) -> None:
        if name not in self.mapping:
            return
        cell = self.cell(name)
        if is_empty(cell):
            # A missing invoice or payment date has a meaning of its own: not invoiced, or unpaid.
            if name == "job_date":
                self.report_missing(name)
            return
        parsed = parse_date(cell, self.orders)
        setattr(self.job, name, parsed.value)
        if parsed.value is None:
            self.report("R15", name, reason=parsed.note)
            return
        clean = parsed.value.isoformat()
        if parsed.was_typed_as_text:
            self.report("R03", name, clean)
        if parsed.could_be_read_two_ways:
            self.report("R04", name, clean, reason=parsed.note)

    def clean_money(self) -> None:
        named = set()
        for name in MONEY_FIELDS:
            if name not in self.mapping:
                continue
            cell = self.cell(name)
            if is_empty(cell):
                if name != "gp_supplied":
                    self.report_missing(name)
                continue
            money = parse_money(cell)
            setattr(self.job, f"{name}_paise", money.paise)
            named.add(money.currency)
            if money.paise is None:
                self.report("R15", name, reason="This could not be read as an amount.")
            elif not is_plain_number(cell, self.table.file_type):
                self.report("R02", name, paise_text(money.paise))
        self.set_currency(named - {None})
        if self.job.revenue_paise is not None and self.job.cost_paise is not None:
            self.job.gp_paise = self.job.revenue_paise - self.job.cost_paise

    def set_currency(self, named: set[str]) -> None:
        stated = clean_text(self.cell("currency"))
        if stated:
            named = named | {currency_code(stated) or stated.upper()}
        if "currency" in self.mapping and not named:
            self.job.row_status = "held"
            self.report("R15", "currency", action="held", reason="The currency is missing.")
            return
        foreign = sorted((named or {self.default_currency}) - {"INR"})
        self.job.currency = foreign[0] if foreign else "INR"
        if foreign:
            self.job.row_status = "held"
            self.report(
                "R15",
                "currency",
                action="held",
                reason=f"The amount is in {foreign[0]}, and SAR has given no exchange rate.",
            )
