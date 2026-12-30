"""Data Hub: uploads, the quality report, records and corrections."""

import uuid
from pathlib import PurePath
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Query, Response, UploadFile
from pydantic import Json

from app.access.checks import require_permission
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.core.errors import AppError
from app.ingestion.read import MAX_BYTES
from app.pipeline import ImportRequest, import_file
from app.reporting.batches import get_batch, get_results, list_batches, summarize
from app.reporting.corrections import corrections_csv, load_corrections
from app.reporting.preview import preview_file
from app.reporting.quality import build_report
from app.reporting.records import RecordQuery, SortKey, load_records
from app.reporting.schemas import (
    BatchList,
    BatchSummary,
    CorrectionList,
    ImportResponse,
    PreviewResponse,
    QualityReport,
    RecordPage,
)
from app.validation.rules import RULES

router = APIRouter(prefix="/batches")
# The Dashboard also needs to know which dataset it shows.
view_data = require_permission("data.view")
view_summary = require_permission("data.view", "dashboard.view")
upload_data = require_permission("data.upload")


def read_upload(file: UploadFile) -> tuple[bytes, str]:
    """Read one byte past the limit, so a larger file is noticed without loading all of it."""
    name = PurePath((file.filename or "").replace("\\", "/")).name[:200]
    return file.file.read(MAX_BYTES + 1), name


@router.post("/preview", dependencies=[upload_data])
def preview(
    user: CurrentUser,
    db: Db,
    file: Annotated[UploadFile, File()],
    sheet: Annotated[str | None, Form()] = None,
) -> PreviewResponse:
    content, name = read_upload(file)
    return preview_file(db, user, content, name, sheet)


@router.post("", status_code=201, dependencies=[upload_data])
def create_batch(
    user: CurrentUser,
    db: Db,
    now: Now,
    response: Response,
    file: Annotated[UploadFile, File()],
    mapping: Annotated[Json[dict[str, str]], Form()],
    sheet: Annotated[str | None, Form()] = None,
    date_basis: Annotated[Literal["shipment_date", "booking_date"] | None, Form()] = None,
    amounts_are_inr: Annotated[bool, Form()] = False,
) -> ImportResponse:
    content, name = read_upload(file)
    # The owner is always the signed-in user, so the website can never replace the SAR dataset.
    request = ImportRequest(content, name, user.id, sheet, mapping, date_basis, amounts_are_inr)
    result = import_file(db, request, now)
    if result.reused:
        response.status_code = 200
    return ImportResponse(batch=summarize(result.batch), reused=result.reused)


@router.get("", dependencies=[view_summary])
def batches(user: CurrentUser, db: Db) -> BatchList:
    return BatchList(batches=[summarize(batch) for batch in list_batches(db, user)])


@router.get("/{batch_id}", dependencies=[view_summary])
def batch_summary(batch_id: uuid.UUID, user: CurrentUser, db: Db) -> BatchSummary:
    return summarize(get_batch(db, user, batch_id))


@router.get("/{batch_id}/quality", dependencies=[view_data])
def quality(batch_id: uuid.UUID, user: CurrentUser, db: Db) -> QualityReport:
    return build_report(db, get_results(db, user, batch_id))


@router.get("/{batch_id}/records", dependencies=[view_data])
def records(
    batch_id: uuid.UUID,
    user: CurrentUser,
    db: Db,
    view: Literal["raw", "clean"] = "clean",
    rule: str | None = None,
    row_status: Literal["accepted", "excluded", "held"] | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    sort: SortKey = "row_number",
    page: Annotated[int, Query(ge=1, le=5000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> RecordPage:
    if rule is not None and rule not in RULES:
        raise AppError(422, "unknown_rule", "There is no rule with that code.")
    query = RecordQuery(view, rule, row_status, search, sort, page, page_size)
    return load_records(db, get_results(db, user, batch_id), query)


@router.get("/{batch_id}/corrections", dependencies=[view_data])
def corrections(batch_id: uuid.UUID, user: CurrentUser, db: Db) -> CorrectionList:
    return load_corrections(db, get_results(db, user, batch_id))


@router.get("/{batch_id}/corrections.csv", response_class=Response, dependencies=[view_data])
def corrections_download(batch_id: uuid.UUID, user: CurrentUser, db: Db) -> Response:
    content = corrections_csv(load_corrections(db, get_results(db, user, batch_id)))
    return Response(
        content.encode(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="corrections.csv"'},
    )
