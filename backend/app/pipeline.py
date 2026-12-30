"""Runs the stages in order: read, store raw, map, normalize, validate, save.

The rules themselves live in ingestion, normalization and validation.
"""

import hashlib
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.audit import record
from app.core.errors import AppError
from app.core.logging import log_event
from app.ingestion.mapping import (
    available_fields,
    check_mapping,
    hash_choices,
    heading_currency,
    suggest_date_basis,
    suggest_mapping,
)
from app.ingestion.read import Table, read_table
from app.models import DataIssue, RawRecord, Shipment, UploadBatch, User
from app.normalization.jobs import CleanFile, normalize
from app.org.projects import REVIEW_PROJECT_ID
from app.validation.checks import run_checks

# Change this whenever a rule changes. Older batches keep the results of the version they used.
PIPELINE_VERSION = "1"


@dataclass(frozen=True)
class ImportRequest:
    content: bytes
    file_name: str
    owner_user_id: uuid.UUID | None  # None loads the shared SAR dataset
    sheet: str | None = None
    mapping: dict[str, str] | None = None  # None uses the suggested mapping
    date_basis: str | None = None  # None uses what the heading says
    amounts_are_inr: bool = False  # the user's answer when the file doesn't name a currency


@dataclass(frozen=True)
class ImportResult:
    batch: UploadBatch
    reused: bool


@contextmanager
def stage(name: str, batch_id: uuid.UUID, **counts: int) -> Iterator[None]:
    started = time.perf_counter()
    yield
    duration = round((time.perf_counter() - started) * 1000)
    log_event("pipeline_stage", stage=name, batch_id=batch_id, duration_ms=duration, **counts)


def import_file(db: Session, request: ImportRequest, now: datetime) -> ImportResult:
    """Process a file, or return the batch that already holds the same file and choices."""
    batch_id = uuid.uuid4()
    with stage("read", batch_id):
        table = read_table(request.content, request.file_name, request.sheet)
    batch = prepare_batch(batch_id, request, table, now)
    default_currency = choose_currency(batch.column_mapping, request.amounts_are_inr)

    # Two identical uploads at the same moment take turns, so the second finds the first.
    lock = "|".join((str(batch.owner_user_id), batch.file_sha256, batch.mapping_hash))
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(lock, 0))))
    if existing := find_completed_copy(db, batch):
        db.rollback()  # releases the lock
        log_event("pipeline_reused", batch_id=existing.id)
        return ImportResult(existing, reused=True)

    failed = copy_as_failed(batch)
    try:
        process(db, batch, table, default_currency, now)
        record_upload(db, batch, now)
        db.commit()
    except Exception:
        db.rollback()
        db.add(failed)
        db.flush()
        record_upload(db, failed, now)
        db.commit()
        log_event("pipeline_failed", batch_id=batch_id)
        raise
    return ImportResult(batch, reused=False)


def record_upload(db: Session, batch: UploadBatch, now: datetime) -> None:
    owner = db.get(User, batch.owner_user_id) if batch.owner_user_id else None
    # Only the owner may see an upload, so the history doesn't give its file name.
    label = "File upload" if owner else "Shared dataset"
    details = {"status": batch.status, "rows": batch.rows_received}
    record(db, owner, "data.uploaded", ("dataset", batch.id, label), now, details)


def prepare_batch(
    batch_id: uuid.UUID, request: ImportRequest, table: Table, now: datetime
) -> UploadBatch:
    mapping = request.mapping if request.mapping is not None else suggest_mapping(table.headings)
    check_mapping(mapping, table.headings)
    date_basis = request.date_basis or suggest_date_basis(mapping)
    if date_basis not in ("shipment_date", "booking_date"):
        raise AppError(
            422, "date_basis_needed", "Choose whether the job date is a shipment or booking date."
        )
    return UploadBatch(
        id=batch_id,
        owner_user_id=request.owner_user_id,
        project_id=None if request.owner_user_id else REVIEW_PROJECT_ID,
        file_name=request.file_name,
        file_sha256=hashlib.sha256(request.content).hexdigest(),
        sheet_name=table.sheet_name,
        headings=table.headings,
        column_mapping=mapping,
        mapping_hash=hash_choices(mapping, table.sheet_name, date_basis),
        date_basis=date_basis,
        available_fields=available_fields(mapping),
        pipeline_version=PIPELINE_VERSION,
        status="processing",
        created_at=now,
    )


def choose_currency(mapping: dict[str, str], amounts_are_inr: bool) -> str:
    named = heading_currency(mapping)
    if named is None and "currency" not in mapping and not amounts_are_inr:
        raise AppError(
            422, "currency_unconfirmed", "The file doesn't name a currency. Confirm it is INR."
        )
    return named or "INR"


def find_completed_copy(db: Session, batch: UploadBatch) -> UploadBatch | None:
    return db.scalar(
        select(UploadBatch).where(
            UploadBatch.owner_user_id.is_not_distinct_from(batch.owner_user_id),
            UploadBatch.file_sha256 == batch.file_sha256,
            UploadBatch.mapping_hash == batch.mapping_hash,
            UploadBatch.pipeline_version == batch.pipeline_version,
            UploadBatch.status == "completed",
        )
    )


def copy_as_failed(batch: UploadBatch) -> UploadBatch:
    columns = [column.key for column in UploadBatch.__table__.columns]
    values = {name: getattr(batch, name) for name in columns}
    message = "The file could not be processed. Nothing from it was saved."
    return UploadBatch(**values | {"status": "failed", "error_message": message})


def process(
    db: Session, batch: UploadBatch, table: Table, default_currency: str, now: datetime
) -> None:
    """Everything here happens in one transaction, so a failure leaves nothing half saved."""
    rows = len(table.rows)
    with stage("store_raw", batch.id, rows=rows, empty_rows_skipped=table.empty_rows_skipped):
        db.add(batch)
        db.flush()
        raw_ids = store_raw(db, batch.id, table)
    with stage("normalize", batch.id, rows=rows):
        clean = normalize(table, batch.column_mapping, default_currency)
    with stage("validate", batch.id, rows=rows):
        run_checks(table, batch.column_mapping, clean)
    with stage("save", batch.id, rows=rows, issues=len(clean.issues)):
        save_clean(db, batch.id, clean, raw_ids)
        statuses = [job.row_status for job in clean.jobs]
        batch.rows_received = rows
        batch.rows_accepted = statuses.count("accepted")
        batch.rows_excluded = statuses.count("excluded")
        batch.rows_held = statuses.count("held")
        batch.rows_arrived_clean = rows - count_unclean_rows(clean)
        batch.status = "completed"
        batch.completed_at = now
        db.flush()


def store_raw(db: Session, batch_id: uuid.UUID, table: Table) -> dict[int, uuid.UUID]:
    ids = {row.number: uuid.uuid4() for row in table.rows}
    records = [
        {"id": ids[row.number], "batch_id": batch_id, "row_number": row.number, "cells": row.cells}
        for row in table.rows
    ]
    db.execute(insert(RawRecord), records)
    return ids


def save_clean(
    db: Session, batch_id: uuid.UUID, clean: CleanFile, raw_ids: dict[int, uuid.UUID]
) -> None:
    jobs = []
    for job in clean.jobs:
        values = asdict(job)
        raw_id = raw_ids[values.pop("row_number")]
        jobs.append({"id": uuid.uuid4(), "batch_id": batch_id, "raw_record_id": raw_id, **values})
    db.execute(insert(Shipment), jobs)
    issues = [
        {
            "id": uuid.uuid4(),
            "batch_id": batch_id,
            "raw_record_id": raw_ids[issue.row_number] if issue.row_number else None,
            "rule_code": issue.rule_code,
            "field": issue.field,
            "raw_value": issue.raw_value,
            "clean_value": issue.clean_value,
            "action": issue.final_action,
            "reason": issue.final_reason,
            "needs_source_fix": issue.rule.needs_source_fix,
            "details": issue.details,
        }
        for issue in clean.issues
    ]
    if issues:
        db.execute(insert(DataIssue), issues)


def count_unclean_rows(clean: CleanFile) -> int:
    return len({i.row_number for i in clean.issues if i.row_number and i.rule.lowers_score})
