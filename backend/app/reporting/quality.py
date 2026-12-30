"""The data quality report: the bridge, issues by rule, and questions only SAR can answer."""

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ingestion.mapping import FIELD_BY_NAME
from app.ingestion.read import BLANK, FileType
from app.models import DataIssue, RawRecord, Shipment, UploadBatch
from app.normalization.money import is_plain_number, parse_money
from app.reporting.batches import named, summarize
from app.reporting.bridge import BridgeRow, build_bridge
from app.reporting.schemas import (
    Bridge,
    BridgeStepOut,
    IssueExample,
    IssueGroup,
    OpenQuestion,
    OtherRule,
    QualityReport,
    Totals,
)
from app.validation.rules import RULES

EXAMPLES = 5
# Rules that need a column the file may not have.
RULE_NEEDS = {
    "R06": ["gp_supplied"],
    "R09": ["trade_lane"],
    "R10": ["shipment_type", "containers"],
    "R14": ["gp_supplied"],
    "R16": ["invoice_date", "payment_date"],
}


def build_report(db: Session, batch: UploadBatch) -> QualityReport:
    issues = group_issues(db, batch)
    return QualityReport(
        batch=summarize(batch),
        bridge=load_bridge(db, batch),
        issues=issues,
        other_rules=rules_without_issues(batch, {group.rule_code for group in issues}),
        open_questions=open_questions(db, batch, issues),
    )


def load_bridge(db: Session, batch: UploadBatch) -> Bridge:
    file_type: FileType = "xlsx" if batch.sheet_name else "csv"
    mapping = batch.column_mapping
    rows = []
    for cells, job in db.execute(
        select(RawRecord.cells, Shipment)
        .join(Shipment, Shipment.raw_record_id == RawRecord.id)
        .where(RawRecord.batch_id == batch.id)
    ):

        def plain_paise(field: str, cells=cells) -> int:
            cell = cells[mapping[field]] if field in mapping else BLANK
            return (parse_money(cell).paise or 0) if is_plain_number(cell, file_type) else 0

        rows.append(
            BridgeRow(
                row_status=job.row_status,
                raw_revenue=plain_paise("revenue"),
                raw_cost=plain_paise("cost"),
                raw_gp=plain_paise("gp_supplied"),
                revenue=job.revenue_paise,
                cost=job.cost_paise,
                gp_supplied=job.gp_supplied_paise,
                gp=job.gp_paise,
            )
        )
    has_supplied_gp = "gp_supplied" in mapping
    steps = build_bridge(rows, has_supplied_gp)
    before, after = steps[0], steps[-1]
    return Bridge(
        has_supplied_gp=has_supplied_gp,
        before=Totals(revenue_paise=before.revenue_paise, gp_paise=before.gp_paise),
        after=Totals(revenue_paise=after.revenue_paise, gp_paise=after.gp_paise),
        change=Totals(
            revenue_paise=after.revenue_paise - before.revenue_paise,
            gp_paise=after.gp_paise - before.gp_paise,
        ),
        steps=[
            BridgeStepOut(
                key=s.key, revenue_paise=s.revenue_paise, gp_paise=s.gp_paise, rows=s.rows
            )
            for s in steps
        ],
    )


def group_issues(db: Session, batch: UploadBatch) -> list[IssueGroup]:
    """Counts are rows, so a row with two unreadable values under one rule counts once."""
    found = defaultdict(list)
    for issue, row_number, job_no in db.execute(
        select(DataIssue, RawRecord.row_number, Shipment.job_no)
        .outerjoin(RawRecord, RawRecord.id == DataIssue.raw_record_id)
        .outerjoin(Shipment, Shipment.raw_record_id == DataIssue.raw_record_id)
        .where(DataIssue.batch_id == batch.id)
        .order_by(DataIssue.rule_code, RawRecord.row_number, DataIssue.raw_value)
    ):
        found[issue.rule_code].append((issue, row_number, job_no))

    groups = []
    for code, entries in found.items():
        rule = RULES[code]
        whole_file = entries[0][1] is None
        rows_by_action = defaultdict(set)
        for issue, row_number, _ in entries:
            rows_by_action[issue.action].add(row_number or issue.id)
        groups.append(
            IssueGroup(
                rule_code=code,
                title=rule.title,
                why=rule.why,
                count=len(set().union(*rows_by_action.values())),
                actions={action: len(rows) for action, rows in rows_by_action.items()},
                about_whole_file=whole_file,
                needs_source_fix=rule.needs_source_fix,
                lowers_score=rule.lowers_score,
                examples=[
                    IssueExample(
                        row_number=row_number,
                        job_no=job_no,
                        field=FIELD_BY_NAME[issue.field].label if issue.field else None,
                        raw_value=issue.raw_value,
                        clean_value=issue.clean_value,
                        action=issue.action,
                        reason=issue.reason,
                    )
                    for issue, row_number, job_no in entries[:EXAMPLES]
                ],
            )
        )
    return groups


def rules_without_issues(batch: UploadBatch, found: set[str]) -> list[OtherRule]:
    """A rule that ran and found nothing is different from a rule that could not run."""
    result = []
    for code, rule in RULES.items():
        if code in found:
            continue
        missing = [f for f in RULE_NEEDS.get(code, []) if f not in batch.available_fields]
        result.append(
            OtherRule(
                rule_code=code,
                title=rule.title,
                status="unavailable" if missing else "none_found",
                missing_fields=named(missing),
            )
        )
    return result


def open_questions(db: Session, batch: UploadBatch, issues: list[IssueGroup]) -> list[OpenQuestion]:
    questions = [
        OpenQuestion(rule_code=g.rule_code, question=question, count=g.count)
        for g in issues
        if (question := RULES[g.rule_code].question)
    ]
    cancelled = db.scalar(
        select(func.count()).where(
            Shipment.batch_id == batch.id,
            Shipment.row_status == "accepted",
            func.lower(Shipment.status) == "cancelled",
        )
    )
    if cancelled:
        text = "Cancelled jobs are included in the totals. Should they be?"
        questions.append(OpenQuestion(rule_code=None, question=text, count=cancelled))
    missing = [f.label.lower() for f in summarize(batch).unavailable_fields if f.name in ASKED_FOR]
    if missing:
        text = f"Can you supply these columns: {', '.join(missing)}?"
        questions.append(OpenQuestion(rule_code=None, question=text, count=None))
    return questions


# Columns the assignment's filters and measures need.
ASKED_FOR = {"branch", "mode", "direction", "invoice_date", "payment_date", "status"}
