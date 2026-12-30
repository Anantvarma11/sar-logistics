"""Enquiries in the database. Every function takes the signed-in user and stays in their rows."""

import uuid
from collections import Counter
from collections.abc import Sequence
from datetime import date, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.audit import record
from app.core.clock import india_date
from app.core.errors import AppError
from app.crm.schemas import (
    CrmCounts,
    EnquiryChanges,
    EnquiryDetail,
    EnquiryInput,
    EnquiryList,
    EnquiryOut,
    EventOut,
    StageMove,
)
from app.crm.stages import NEXT_STAGES, OPEN_STAGES, STAGES, FollowUp, can_move, follow_up_status
from app.models import Enquiry, EnquiryEvent, User

FOLLOW_UPS: tuple[FollowUp, ...] = ("overdue", "today", "upcoming")
STORED = [name for name in EnquiryOut.model_fields if name not in ("follow_up", "next_stages")]


def describe(enquiry: Enquiry, today: date) -> EnquiryOut:
    return EnquiryOut(
        **{name: getattr(enquiry, name) for name in STORED},
        follow_up=follow_up_status(enquiry.stage, enquiry.follow_up_date, today),
        next_stages=list(NEXT_STAGES[enquiry.stage]),
    )


def list_enquiries(db: Session, user: User, now: datetime) -> EnquiryList:
    """Every enquiry the user has: open ones by follow-up date, then closed ones, newest first."""
    today = india_date(now)
    rows = db.scalars(select(Enquiry).where(Enquiry.created_by_user_id == user.id)).all()
    open_first = sorted(
        (e for e in rows if e.stage in OPEN_STAGES), key=lambda e: (e.follow_up_date, e.created_at)
    )
    closed = sorted(
        (e for e in rows if e.stage not in OPEN_STAGES), key=lambda e: e.updated_at, reverse=True
    )
    enquiries = [describe(enquiry, today) for enquiry in (*open_first, *closed)]
    return EnquiryList(today=today, counts=count_enquiries(enquiries), enquiries=enquiries)


def count_enquiries(enquiries: Sequence[EnquiryOut]) -> CrmCounts:
    follow_ups = Counter(enquiry.follow_up for enquiry in enquiries)
    stages = Counter(enquiry.stage for enquiry in enquiries)
    return CrmCounts(
        total=len(enquiries),
        samples=sum(enquiry.is_sample for enquiry in enquiries),
        follow_ups={name: follow_ups[name] for name in FOLLOW_UPS},
        stages={stage: stages[stage] for stage in STAGES},
    )


def find_enquiry(db: Session, user: User, enquiry_id: uuid.UUID) -> Enquiry:
    """Someone else's enquiry gives the same answer as one that doesn't exist."""
    enquiry = db.scalar(
        select(Enquiry)
        .where(Enquiry.id == enquiry_id, Enquiry.created_by_user_id == user.id)
        .execution_options(populate_existing=True)
    )
    if enquiry is None:
        raise AppError(404, "enquiry_not_found", "This enquiry doesn't exist.")
    return enquiry


def get_enquiry(db: Session, user: User, enquiry_id: uuid.UUID, now: datetime) -> EnquiryDetail:
    enquiry = find_enquiry(db, user, enquiry_id)
    events = db.execute(
        select(EnquiryEvent, User.display_name)
        .join(User, User.id == EnquiryEvent.changed_by_user_id)
        .where(EnquiryEvent.enquiry_id == enquiry.id)
        .order_by(EnquiryEvent.created_at)
    )
    return EnquiryDetail(
        **vars(describe(enquiry, india_date(now))),
        history=[
            EventOut(
                from_stage=event.from_stage,
                to_stage=event.to_stage,
                changed_by=name,
                created_at=event.created_at,
            )
            for event, name in events
        ],
    )


def add_enquiry(db: Session, user: User, form: EnquiryInput, now: datetime) -> EnquiryDetail:
    enquiry = Enquiry(
        **form.model_dump(),
        created_by_user_id=user.id,
        stage="New",
        is_sample=False,
        created_at=now,
        updated_at=now,
    )
    db.add(enquiry)
    db.flush()
    record_event(db, user, enquiry.id, None, "New", now)
    record(db, user, "enquiry.created", about(enquiry.id), now)
    db.commit()
    return get_enquiry(db, user, enquiry.id, now)


def about(enquiry_id: uuid.UUID) -> tuple[str, uuid.UUID, str]:
    """The audit history is read by people who can't open this, so it doesn't name the customer."""
    return ("enquiry", enquiry_id, "Enquiry")


def record_event(
    db: Session, user: User, enquiry_id: uuid.UUID, old: str | None, new: str, now: datetime
) -> None:
    db.add(
        EnquiryEvent(
            enquiry_id=enquiry_id,
            changed_by_user_id=user.id,
            from_stage=old,
            to_stage=new,
            created_at=now,
        )
    )


def edit_enquiry(
    db: Session, user: User, enquiry_id: uuid.UUID, changes: EnquiryChanges, now: datetime
) -> EnquiryDetail:
    """The stage is checked inside the UPDATE, so an edit can't slip in after a Won or Lost."""
    edited = db.execute(
        update(Enquiry)
        .where(
            Enquiry.id == enquiry_id,
            Enquiry.created_by_user_id == user.id,
            Enquiry.stage.in_(OPEN_STAGES),
        )
        .values(**changes.model_dump(exclude_unset=True), updated_at=now)
    )
    if edited.rowcount == 0:
        enquiry = find_enquiry(db, user, enquiry_id)
        message = f"This enquiry is {enquiry.stage}, so it can't be edited."
        raise AppError(409, "enquiry_closed", message, {"stage": enquiry.stage})
    db.commit()
    return get_enquiry(db, user, enquiry_id, now)


def move_enquiry(
    db: Session, user: User, enquiry_id: uuid.UUID, move: StageMove, now: datetime
) -> EnquiryDetail:
    """When two people move the same enquiry at once, Postgres lets only the first UPDATE match."""
    old, new = move.from_stage, move.to_stage
    if not can_move(old, new):
        find_enquiry(db, user, enquiry_id)
        raise AppError(409, "move_not_allowed", f"An enquiry can't move from {old} to {new}.")
    moved = db.execute(
        update(Enquiry)
        .where(
            Enquiry.id == enquiry_id,
            Enquiry.created_by_user_id == user.id,
            Enquiry.stage == old,
        )
        .values(stage=new, updated_at=now)
    )
    if moved.rowcount == 0:
        enquiry = find_enquiry(db, user, enquiry_id)
        message = f"This enquiry has already been moved to {enquiry.stage}. Nothing was changed."
        raise AppError(409, "stage_changed", message, {"stage": enquiry.stage})
    record_event(db, user, enquiry_id, old, new, now)
    record(db, user, "enquiry.moved", about(enquiry_id), now, {"from": old, "to": new})
    db.commit()
    return get_enquiry(db, user, enquiry_id, now)
