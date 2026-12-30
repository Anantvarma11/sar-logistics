"""Which datasets a user may see, and a summary of each."""

import uuid
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.ingestion.mapping import FIELD_BY_NAME, FIELDS, heading_currency
from app.models import UploadBatch, User
from app.org.projects import openable_projects
from app.reporting.schemas import BatchSummary, CombinedField, NamedField


def visible_to(user: User):
    """The one rule for datasets: the user's own uploads, and those of projects they can open.

    Every query for a dataset starts here, so no page or download can skip it.
    """
    return select(UploadBatch).where(
        or_(
            UploadBatch.owner_user_id == user.id,
            UploadBatch.project_id.in_(openable_projects(user.id)),
        )
    )


def list_batches(db: Session, user: User) -> list[UploadBatch]:
    return list(db.scalars(visible_to(user).order_by(UploadBatch.created_at.desc())))


def get_batch(db: Session, user: User, batch_id: uuid.UUID) -> UploadBatch:
    batch = db.scalar(visible_to(user).where(UploadBatch.id == batch_id))
    if batch is None:
        raise AppError(404, "batch_not_found", "This dataset doesn't exist.")
    return batch


def get_results(db: Session, user: User, batch_id: uuid.UUID) -> UploadBatch:
    """A batch whose processing finished, so its rows can be shown."""
    batch = get_batch(db, user, batch_id)
    if batch.status != "completed":
        raise AppError(404, "no_results", "This upload wasn't processed, so it has no results.")
    return batch


def default_batch_id(db: Session, user: User) -> uuid.UUID | None:
    """The newest shared dataset the user can open. Their own upload never becomes the default."""
    newest = (
        visible_to(user)
        .where(UploadBatch.owner_user_id.is_(None), UploadBatch.status == "completed")
        .order_by(UploadBatch.created_at.desc())
        .limit(1)
    )
    batch = db.scalar(newest)
    return batch.id if batch else None


def percent(part: int, whole: int, places: str) -> float | None:
    """Rounded half up. None when there is nothing to divide by."""
    if whole == 0:
        return None
    return float((Decimal(part) * 100 / Decimal(whole)).quantize(Decimal(places), ROUND_HALF_UP))


def named(fields) -> list[NamedField]:
    return [NamedField(name=name, label=FIELD_BY_NAME[name].label) for name in fields]


def currency_source(mapping: dict[str, str]) -> str:
    """A file with neither a column nor a named heading is only processed if the user confirms."""
    if "currency" in mapping:
        return "column"
    return "headings" if heading_currency(mapping) else "confirmed"


def combined_fields(mapping: dict[str, str]) -> list[CombinedField]:
    """One trade lane column holds both ports. It stays whole, as some codes are in doubt."""
    ports = ("origin", "destination")
    if "trade_lane" not in mapping:
        return []
    column = mapping["trade_lane"]
    return [
        CombinedField(name=name, label=FIELD_BY_NAME[name].label, column=column)
        for name in ports
        if name not in mapping
    ]


def summarize(batch: UploadBatch) -> BatchSummary:
    source = currency_source(batch.column_mapping)
    combined = combined_fields(batch.column_mapping)
    # The currency is known without a column of its own, so it is not unavailable either.
    known = {"currency", *batch.available_fields, *(field.name for field in combined)}
    missing = [f.name for f in FIELDS if not f.required and f.name not in known]
    score = None
    if batch.status == "completed":
        score = percent(batch.rows_arrived_clean, batch.rows_received, "0.1")
    used = set(batch.column_mapping.values())
    return BatchSummary(
        id=batch.id,
        file_name=batch.file_name,
        sheet_name=batch.sheet_name,
        is_shared=batch.owner_user_id is None,
        status=batch.status,
        error_message=batch.error_message,
        date_basis=batch.date_basis,
        created_at=batch.created_at,
        processed_at=batch.completed_at,
        rows_received=batch.rows_received,
        rows_accepted=batch.rows_accepted,
        rows_excluded=batch.rows_excluded,
        rows_held=batch.rows_held,
        rows_arrived_clean=batch.rows_arrived_clean,
        quality_score_pct=score,
        currency_source=source,
        unavailable_fields=named(missing),
        combined_fields=combined,
        unmapped_columns=[heading for heading in batch.headings if heading not in used],
    )
