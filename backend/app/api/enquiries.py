"""CRM: enquiries, their stages and follow-ups."""

import uuid
from typing import Literal

from fastapi import APIRouter

from app.access.checks import require_permission
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.crm.samples import add_samples
from app.crm.schemas import (
    EnquiryChanges,
    EnquiryDetail,
    EnquiryInput,
    EnquiryList,
    SamplesAdded,
    StageMove,
)
from app.crm.service import add_enquiry, edit_enquiry, get_enquiry, list_enquiries, move_enquiry
from app.crm.stages import Stage

router = APIRouter(prefix="/enquiries")
view_own = require_permission("crm.view")
edit_own = require_permission("crm.edit")


@router.get("", dependencies=[view_own])
def enquiries(
    user: CurrentUser,
    db: Db,
    now: Now,
    view: Literal["all", "overdue", "today", "upcoming"] = "all",
    stage: Stage | None = None,
) -> EnquiryList:
    found = list_enquiries(db, user, now)
    found.enquiries = [
        enquiry
        for enquiry in found.enquiries
        if view in ("all", enquiry.follow_up) and stage in (None, enquiry.stage)
    ]
    return found


@router.post("", status_code=201, dependencies=[edit_own])
def create(user: CurrentUser, db: Db, now: Now, form: EnquiryInput) -> EnquiryDetail:
    return add_enquiry(db, user, form, now)


@router.post("/samples", dependencies=[edit_own])
def samples(user: CurrentUser, db: Db, now: Now) -> SamplesAdded:
    return SamplesAdded(added=add_samples(db, user, now))


@router.get("/{enquiry_id}", dependencies=[view_own])
def enquiry(enquiry_id: uuid.UUID, user: CurrentUser, db: Db, now: Now) -> EnquiryDetail:
    return get_enquiry(db, user, enquiry_id, now)


@router.patch("/{enquiry_id}", dependencies=[edit_own])
def edit(
    enquiry_id: uuid.UUID, user: CurrentUser, db: Db, now: Now, changes: EnquiryChanges
) -> EnquiryDetail:
    return edit_enquiry(db, user, enquiry_id, changes, now)


@router.post("/{enquiry_id}/stage", dependencies=[edit_own])
def move(
    enquiry_id: uuid.UUID, user: CurrentUser, db: Db, now: Now, move: StageMove
) -> EnquiryDetail:
    return move_enquiry(db, user, enquiry_id, move, now)
