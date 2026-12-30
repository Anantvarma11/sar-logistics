"""The list of issues that branches should fix in their own files, on screen and as a CSV."""

import csv
import io
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.mapping import FIELD_BY_NAME
from app.models import DataIssue, RawRecord, Shipment, UploadBatch
from app.reporting.schemas import Correction, CorrectionGroup, CorrectionList
from app.validation.rules import RULES

WHOLE_FILE, NO_ZONE = "Whole file", "No zone"


def load_corrections(db: Session, batch: UploadBatch) -> CorrectionList:
    groups: dict[str, list[Correction]] = defaultdict(list)
    zone_names: dict[str, str | None] = {}
    for issue, row_number, job in db.execute(
        select(DataIssue, RawRecord.row_number, Shipment)
        .outerjoin(RawRecord, RawRecord.id == DataIssue.raw_record_id)
        .outerjoin(Shipment, Shipment.raw_record_id == DataIssue.raw_record_id)
        .where(DataIssue.batch_id == batch.id, DataIssue.needs_source_fix)
        .order_by(DataIssue.rule_code, RawRecord.row_number, DataIssue.raw_value)
    ):
        if job is None:
            code, zone = WHOLE_FILE, None
        else:
            code, zone = job.zone_code or job.zone or NO_ZONE, job.zone
        zone_names[code] = zone
        rule = RULES[issue.rule_code]
        groups[code].append(
            Correction(
                rule_code=issue.rule_code,
                issue=rule.title,
                # A missing job has no row, so its number comes from the issue itself.
                job_no=job.job_no if job else issue.raw_value,
                row_number=row_number,
                branch=job.branch if job else None,
                field=FIELD_BY_NAME[issue.field].label if issue.field else None,
                raw_value=issue.raw_value,
                suggested_value=issue.clean_value,
                what_to_do=rule.branch_action or "",
                details=issue.reason,
            )
        )
    order = sorted(groups, key=lambda code: (code == WHOLE_FILE, code == NO_ZONE, code))
    return CorrectionList(
        count=sum(len(items) for items in groups.values()),
        has_branch="branch" in batch.available_fields,
        groups=[
            CorrectionGroup(
                zone_code=code, zone=zone_names[code], count=len(groups[code]), items=groups[code]
            )
            for code in order
        ],
    )


def safe_cell(value: object) -> str:
    """Stop a spreadsheet from running a value as a formula."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def corrections_csv(corrections: CorrectionList) -> str:
    headings = [
        "Zone code", "Zone", "Branch", "Job number", "Row in file", "Rule", "Issue", "Column",
        "Value in file", "Suggested value", "What to do", "Details",
    ]  # fmt: skip
    rows = [
        [
            group.zone_code, group.zone, item.branch, item.job_no, item.row_number, item.rule_code,
            item.issue, item.field, item.raw_value, item.suggested_value, item.what_to_do,
            item.details,
        ]
        for group in corrections.groups
        for item in group.items
    ]  # fmt: skip
    if not corrections.has_branch:
        for row in (headings, *rows):
            del row[2]
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headings)
    writer.writerows([safe_cell(value) for value in row] for row in rows)
    # The mark at the start tells Excel the file is UTF-8, so that ₹ displays correctly.
    return "\ufeff" + buffer.getvalue()
