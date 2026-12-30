"""What the user sees before processing. Nothing is saved."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.mapping import FIELDS, heading_currency, suggest_date_basis, suggest_mapping
from app.ingestion.read import read_table
from app.models import UploadBatch, User
from app.normalization.jobs import as_text
from app.reporting.schemas import MappableField, PreviewResponse, SampleRow

SAMPLE_ROWS = 10


def preview_file(
    db: Session, user: User, content: bytes, file_name: str, sheet: str | None
) -> PreviewResponse:
    table = read_table(content, file_name, sheet)
    last = last_confirmed(db, user, table.headings)
    mapping = last.column_mapping if last else suggest_mapping(table.headings)
    return PreviewResponse(
        file_name=file_name,
        sheets=table.sheet_names,
        sheet=table.sheet_name,
        headings=table.headings,
        rows_found=len(table.rows),
        sample_rows=[
            SampleRow(row_number=row.number, values=[as_text(row.cells[h]) for h in table.headings])
            for row in table.rows[:SAMPLE_ROWS]
        ],
        fields=[MappableField(name=f.name, label=f.label, required=f.required) for f in FIELDS],
        suggested_mapping=mapping,
        suggested_date_basis=last.date_basis if last else suggest_date_basis(mapping),
        currency_is_named=heading_currency(mapping) is not None or "currency" in mapping,
        uses_last_confirmed_mapping=last is not None,
    )


def last_confirmed(db: Session, user: User, headings: list[str]) -> UploadBatch | None:
    """The user's newest processed upload with the same columns in the same order."""
    return db.scalar(
        select(UploadBatch)
        .where(
            UploadBatch.owner_user_id == user.id,
            UploadBatch.status == "completed",
            UploadBatch.headings == headings,
        )
        .order_by(UploadBatch.created_at.desc())
        .limit(1)
    )
