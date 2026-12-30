"""Support requests: Open -> In Progress -> Resolved, and back to Open with a message.

The person who asked and people with support.manage can read and reply. For anyone else the request
doesn't exist.
"""

import uuid
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session, aliased

from app.audit import record
from app.core.errors import AppError
from app.models import SupportMessage, SupportRequest, User
from app.notices import holders, notify
from app.support.schemas import (
    SupportDetail,
    SupportInput,
    SupportList,
    SupportMessageOut,
    SupportRow,
)

MANAGE = "support.manage"
WORDS = {"open": "Open", "in_progress": "In Progress", "resolved": "Resolved"}


def find_request(
    db: Session, user: User, held: Collection[str], request_id: uuid.UUID
) -> SupportRequest:
    request = db.get(SupportRequest, request_id, populate_existing=True)
    if request is None or (request.requester_user_id != user.id and MANAGE not in held):
        raise AppError(404, "support_request_not_found", "This request doesn't exist.")
    return request


def about(request: SupportRequest) -> tuple[str, uuid.UUID, str]:
    """The subject and messages can hold anything, so the audit history gets neither."""
    return ("support_request", request.id, f"Support request ({request.category})")


def tell_the_others(
    db: Session, actor: User, request: SupportRequest, what: str, now: datetime
) -> None:
    """The requester hears from the office, and the office from the requester."""
    link = f"/settings/support?request={request.id}"
    if actor.id != request.requester_user_id:
        text = f"Your support request {what}."
        return notify(db, [request.requester_user_id], "my_support", text, link, now)
    answering = request.assigned_to_user_id
    office = {answering} if answering in holders(db, MANAGE) else holders(db, MANAGE)
    text = f"{actor.display_name}'s support request {what}."
    return notify(db, office, "support_to_answer", text, link, now, actor=actor)


def query_rows():
    requester, assignee = aliased(User), aliased(User)
    return (
        select(SupportRequest, requester, assignee)
        .join(requester, requester.id == SupportRequest.requester_user_id)
        .outerjoin(assignee, assignee.id == SupportRequest.assigned_to_user_id)
    )


def as_row(user: User, request: SupportRequest, requester: User, assignee: User | None) -> dict:
    return {
        **{name: getattr(request, name) for name in ("id", "category", "subject", "status")},
        "requester_name": requester.display_name,
        "is_mine": requester.id == user.id,
        "assigned_to": assignee.display_name if assignee else None,
        "created_at": request.created_at,
        "updated_at": request.updated_at,
    }


def list_requests(db: Session, user: User, held: Collection[str]) -> SupportList:
    query = query_rows().order_by(SupportRequest.updated_at.desc(), SupportRequest.id)
    sees_all = MANAGE in held
    if not sees_all:
        query = query.where(SupportRequest.requester_user_id == user.id)
    rows = [SupportRow(**as_row(user, *found)) for found in db.execute(query)]
    return SupportList(sees_all=sees_all, requests=rows)


def get_detail(
    db: Session, user: User, held: Collection[str], request_id: uuid.UUID
) -> SupportDetail:
    find_request(db, user, held, request_id)
    found = db.execute(query_rows().where(SupportRequest.id == request_id)).one()
    messages = db.execute(
        select(SupportMessage, User.display_name)
        .join(User, User.id == SupportMessage.author_user_id)
        .where(SupportMessage.request_id == request_id)
        .order_by(SupportMessage.created_at, SupportMessage.id)
    )
    request = found[0]
    return SupportDetail(
        **as_row(user, *found),
        related_page=request.related_page,
        resolved_at=request.resolved_at,
        messages=[
            SupportMessageOut(id=m.id, author_name=name, body=m.body, created_at=m.created_at)
            for m, name in messages
        ],
        can_handle=MANAGE in held,
    )


def add_message(db: Session, user: User, request_id: uuid.UUID, body: str, now: datetime) -> None:
    db.add(SupportMessage(request_id=request_id, author_user_id=user.id, body=body, created_at=now))


def create_request(db: Session, user: User, form: SupportInput, now: datetime) -> SupportRequest:
    request = SupportRequest(
        requester_user_id=user.id,
        category=form.category,
        subject=form.subject,
        related_page=form.related_page,
        status="open",
        created_at=now,
        updated_at=now,
    )
    db.add(request)
    db.flush()
    add_message(db, user, request.id, form.description, now)
    record(db, user, "support.created", about(request), now)
    tell_the_others(db, user, request, "is new", now)
    db.commit()
    return request


def reply(
    db: Session,
    user: User,
    held: Collection[str],
    request_id: uuid.UUID,
    body: str,
    now: datetime,
) -> None:
    request = find_request(db, user, held, request_id)
    # The status is part of the UPDATE, so a reply can't slip in after the request is resolved.
    open_now = db.execute(
        update(SupportRequest)
        .where(SupportRequest.id == request_id, SupportRequest.status != "resolved")
        .values(updated_at=now)
    )
    if open_now.rowcount == 0:
        message = "This request is Resolved. Reopen it to add a message."
        raise AppError(409, "support_request_changed", message, {"status": "resolved"})
    add_message(db, user, request_id, body, now)
    record(db, user, "support.replied", about(request), now)
    tell_the_others(db, user, request, "has a new message", now)
    db.commit()


def move(
    db: Session,
    user: User,
    held: Collection[str],
    request_id: uuid.UUID,
    old: str,
    new: str,
    now: datetime,
    **values: object,
) -> SupportRequest:
    """The caller commits. When two people act at once, only the first UPDATE matches."""
    find_request(db, user, held, request_id)
    moved = db.execute(
        update(SupportRequest)
        .where(SupportRequest.id == request_id, SupportRequest.status == old)
        .values(status=new, updated_at=now, **values)
    )
    request = find_request(db, user, held, request_id)
    if moved.rowcount == 0:
        message = f"This request is {WORDS[request.status]}, so it can't become {WORDS[new]}."
        raise AppError(409, "support_request_changed", message, {"status": request.status})
    record(db, user, f"support.{new}", about(request), now, {"from": old, "to": new})
    what = "was opened again" if new == "open" else f"is {WORDS[new]}"
    tell_the_others(db, user, request, what, now)
    return request


def start(
    db: Session, user: User, held: Collection[str], request_id: uuid.UUID, now: datetime
) -> None:
    move(db, user, held, request_id, "open", "in_progress", now, assigned_to_user_id=user.id)
    db.commit()


def resolve(
    db: Session, user: User, held: Collection[str], request_id: uuid.UUID, now: datetime
) -> None:
    move(db, user, held, request_id, "in_progress", "resolved", now, resolved_at=now)
    db.commit()


def reopen(
    db: Session,
    user: User,
    held: Collection[str],
    request_id: uuid.UUID,
    body: str,
    now: datetime,
) -> None:
    move(db, user, held, request_id, "resolved", "open", now, resolved_at=None)
    add_message(db, user, request_id, body, now)
    db.commit()
