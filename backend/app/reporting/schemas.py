"""What the Data Hub endpoints return. Money is always whole paise."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


class NamedField(BaseModel):
    name: str
    label: str


class CombinedField(NamedField):
    column: str  # the file's own heading for the column that holds it


class BatchSummary(BaseModel):
    id: uuid.UUID
    file_name: str
    sheet_name: str | None
    is_shared: bool  # True for the SAR dataset, False for the user's own upload
    status: Literal["processing", "completed", "failed"]
    error_message: str | None
    date_basis: Literal["shipment_date", "booking_date"]
    created_at: datetime
    processed_at: datetime | None
    rows_received: int | None
    rows_accepted: int | None
    rows_excluded: int | None
    rows_held: int | None
    rows_arrived_clean: int | None
    quality_score_pct: float | None
    currency_source: Literal["column", "headings", "confirmed"]  # how it is known to be INR
    unavailable_fields: list[NamedField]  # optional fields this file does not have
    combined_fields: list[CombinedField]  # in the file, but only as part of another column
    unmapped_columns: list[str]


class BatchList(BaseModel):
    batches: list[BatchSummary]


class ImportResponse(BaseModel):
    batch: BatchSummary
    reused: bool


class MappableField(NamedField):
    required: bool


class SampleRow(BaseModel):
    row_number: int
    values: list[str | None]


class PreviewResponse(BaseModel):
    file_name: str
    sheets: list[str]
    sheet: str | None
    headings: list[str]
    rows_found: int
    sample_rows: list[SampleRow]
    fields: list[MappableField]
    suggested_mapping: dict[str, str]
    suggested_date_basis: Literal["shipment_date", "booking_date"] | None
    currency_is_named: bool
    uses_last_confirmed_mapping: bool


class Totals(BaseModel):
    revenue_paise: int
    gp_paise: int


class BridgeStepOut(Totals):
    key: str
    rows: int


class Bridge(BaseModel):
    has_supplied_gp: bool  # False: the "before" GP is the file's revenue minus its cost
    before: Totals
    after: Totals
    change: Totals
    steps: list[BridgeStepOut]


class IssueExample(BaseModel):
    row_number: int | None
    job_no: str | None
    field: str | None
    raw_value: str | None
    clean_value: str | None
    action: str
    reason: str


class IssueGroup(BaseModel):
    rule_code: str
    title: str
    why: str
    count: int
    actions: dict[str, int]  # how many rows were fixed, excluded, flagged or held
    about_whole_file: bool
    needs_source_fix: bool
    lowers_score: bool
    examples: list[IssueExample]


class OtherRule(BaseModel):
    rule_code: str
    title: str
    status: Literal["none_found", "unavailable"]
    missing_fields: list[NamedField]


class OpenQuestion(BaseModel):
    rule_code: str | None
    question: str
    count: int | None


class QualityReport(BaseModel):
    batch: BatchSummary
    bridge: Bridge
    issues: list[IssueGroup]
    other_rules: list[OtherRule]
    open_questions: list[OpenQuestion]


class RecordColumn(BaseModel):
    key: str
    label: str


class RecordCell(BaseModel):
    value: Any
    kind: Literal["text", "number", "date", "money", "bool", "blank", "error"]
    rules: list[str]


class RecordIssue(BaseModel):
    rule_code: str
    title: str
    action: str
    reason: str


class Record(BaseModel):
    row_number: int
    row_status: Literal["accepted", "excluded", "held"]
    currency: str | None
    cells: dict[str, RecordCell]
    issues: list[RecordIssue]


class RecordPage(BaseModel):
    view: Literal["raw", "clean"]
    page: int
    page_size: int
    total_rows: int
    columns: list[RecordColumn]
    rows: list[Record]


class Correction(BaseModel):
    rule_code: str
    issue: str
    job_no: str | None
    row_number: int | None
    branch: str | None
    field: str | None
    raw_value: str | None
    suggested_value: str | None
    what_to_do: str
    details: str


class CorrectionGroup(BaseModel):
    zone_code: str
    zone: str | None
    count: int
    items: list[Correction]


class CorrectionList(BaseModel):
    count: int
    has_branch: bool
    groups: list[CorrectionGroup]
