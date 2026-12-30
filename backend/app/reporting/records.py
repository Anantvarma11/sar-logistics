"""One page of rows, as they were in the file or after cleaning, with each cell's issues."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ingestion.mapping import FIELD_BY_NAME
from app.models import DataIssue, RawRecord, Shipment, UploadBatch
from app.reporting.schemas import Record, RecordCell, RecordColumn, RecordIssue, RecordPage
from app.validation.rules import RULES

SortKey = Literal[
    "row_number", "-row_number", "job_date", "-job_date",
    "revenue_paise", "-revenue_paise", "gp_paise", "-gp_paise",
]  # fmt: skip
SORT_COLUMNS = {
    "row_number": RawRecord.row_number,
    "job_date": Shipment.job_date,
    "revenue_paise": Shipment.revenue_paise,
    "gp_paise": Shipment.gp_paise,
}

# Clean columns in display order: the column, its field, and how it is shown.
CLEAN_COLUMNS = (
    ("job_no", "job_no", "text"),
    ("job_date", "job_date", "date"),
    ("zone", "zone", "text"),
    ("zone_code", "zone", "text"),
    ("branch", "branch", "text"),
    ("salesperson", "salesperson", "text"),
    ("customer", "customer", "text"),
    ("trade_lane", "trade_lane", "text"),
    ("mode", "mode", "text"),
    ("direction", "direction", "text"),
    ("shipment_type", "shipment_type", "text"),
    ("containers", "containers", "number"),
    ("currency", "currency", "text"),
    ("revenue_paise", "revenue", "money"),
    ("cost_paise", "cost", "money"),
    ("gp_paise", "gp_supplied", "money"),
    ("invoice_date", "invoice_date", "date"),
    ("payment_date", "payment_date", "date"),
    ("status", "status", "text"),
)
ALWAYS_SHOWN = {"zone_code", "gp_paise"}
LABELS = {"zone_code": "Zone code", "gp_paise": "Gross profit"}


@dataclass(frozen=True)
class RecordQuery:
    view: Literal["raw", "clean"] = "clean"
    rule: str | None = None
    row_status: Literal["accepted", "excluded", "held"] | None = None
    search: str | None = None
    sort: SortKey = "row_number"
    page: int = 1
    page_size: int = 25


def load_records(db: Session, batch: UploadBatch, query: RecordQuery) -> RecordPage:
    matching = (
        select(RawRecord, Shipment)
        .join(Shipment, Shipment.raw_record_id == RawRecord.id)
        .where(RawRecord.batch_id == batch.id)
    )
    if query.rule:
        affected = select(DataIssue.raw_record_id).where(
            DataIssue.batch_id == batch.id, DataIssue.rule_code == query.rule
        )
        matching = matching.where(RawRecord.id.in_(affected))
    if query.row_status:
        matching = matching.where(Shipment.row_status == query.row_status)
    if query.search:
        names = (Shipment.job_no, Shipment.customer, Shipment.salesperson)
        matching = matching.where(
            or_(*(name.icontains(query.search.strip(), autoescape=True) for name in names))
        )

    total = db.scalar(select(func.count()).select_from(matching.subquery())) or 0
    column = SORT_COLUMNS[query.sort.removeprefix("-")]
    direction = column.desc() if query.sort.startswith("-") else column.asc()
    rows = db.execute(
        matching.order_by(direction.nulls_last(), RawRecord.row_number)
        .limit(query.page_size)
        .offset((query.page - 1) * query.page_size)
    ).all()

    issues = defaultdict(list)
    for issue in db.scalars(
        select(DataIssue)
        .where(DataIssue.raw_record_id.in_([raw.id for raw, _ in rows]))
        .order_by(DataIssue.rule_code)
    ):
        issues[issue.raw_record_id].append(issue)

    columns = _raw_columns(batch) if query.view == "raw" else _clean_columns(batch)
    make_cells = _raw_cells if query.view == "raw" else _clean_cells
    return RecordPage(
        view=query.view,
        page=query.page,
        page_size=query.page_size,
        total_rows=total,
        columns=columns,
        rows=[
            Record(
                row_number=raw.row_number,
                row_status=job.row_status,
                currency=job.currency,
                cells=make_cells(batch, raw, job, columns, _rules_by_field(issues[raw.id])),
                issues=[
                    RecordIssue(
                        rule_code=issue.rule_code,
                        title=RULES[issue.rule_code].title,
                        action=issue.action,
                        reason=issue.reason,
                    )
                    for issue in issues[raw.id]
                ],
            )
            for raw, job in rows
        ],
    )


def _rules_by_field(issues: list[DataIssue]) -> dict[str, list[str]]:
    rules = defaultdict(list)
    for issue in issues:
        if issue.field and issue.rule_code not in rules[issue.field]:
            rules[issue.field].append(issue.rule_code)
    return rules


def _raw_columns(batch: UploadBatch) -> list[RecordColumn]:
    return [RecordColumn(key=heading, label=heading) for heading in batch.headings]


def _clean_columns(batch: UploadBatch) -> list[RecordColumn]:
    return [
        RecordColumn(key=key, label=LABELS.get(key, FIELD_BY_NAME[field].label))
        for key, field, _ in CLEAN_COLUMNS
        if key in ALWAYS_SHOWN or FIELD_BY_NAME[field].required or field in batch.available_fields
    ]


def _raw_cells(batch, raw, job, columns, rules) -> dict[str, RecordCell]:
    field_of = {heading: field for field, heading in batch.column_mapping.items()}
    return {
        column.key: RecordCell(
            value=raw.cells[column.key]["v"],
            kind=raw.cells[column.key]["t"],
            rules=rules.get(field_of.get(column.key), []),
        )
        for column in columns
    }


def _clean_cells(batch, raw, job, columns, rules) -> dict[str, RecordCell]:
    shown = {column.key for column in columns}
    cells = {}
    for key, field, kind in CLEAN_COLUMNS:
        if key not in shown:
            continue
        value = getattr(job, key)
        if value is not None and kind == "number":
            value = f"{value.normalize():f}"
        # One field can fill two columns. The zone's issues are marked on its name only.
        marks = [] if key == "zone_code" else rules.get(field, [])
        cells[key] = RecordCell(value=value, kind="blank" if value is None else kind, rules=marks)
    return cells
