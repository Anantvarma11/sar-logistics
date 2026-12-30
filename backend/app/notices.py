"""Notices inside the app. Each is saved in the same transaction as the event it is about.

Nothing here sends email or any other message.
"""

import uuid
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import MutedNotice, Notice, RolePermission, User, UserRole

PAGE_SIZE = 20


@dataclass(frozen=True)
class Kind:
    label: str
    permission: str | None = None  # without it, this kind never arrives
    can_mute: bool = True


KINDS = {
    "my_request": Kind("My access request changed"),
    "request_to_decide": Kind("An access request needs a decision", "requests.decide"),
    "my_support": Kind("My support request got a reply or changed"),
    "support_to_answer": Kind("A support request needs an answer", "support.manage"),
    "account": Kind("My password, roles or account status changed", can_mute=False),
}


class NoticeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    text: str
    link: str
    created_at: datetime
    read_at: datetime | None


class NoticeSwitch(BaseModel):
    kind: str
    label: str
    is_on: bool
    can_mute: bool


class NoticePage(BaseModel):
    unread: int
    total: int
    page: int
    page_size: int
    notices: list[NoticeOut]
    switches: list[NoticeSwitch]


def notify(
    db: Session,
    users: Iterable[uuid.UUID],
    kind: str,
    text: str,
    link: str,
    now: datetime,
    *,
    actor: User | None = None,
) -> None:
    """The caller commits. People aren't told about what they did themselves."""
    wanted = set(users) - ({actor.id} if actor else set())
    muted = select(MutedNotice.user_id).where(MutedNotice.kind == kind)
    # A sample user can never sign in, so nobody would read theirs.
    query = select(User.id).where(User.id.in_(wanted), ~User.is_sample)
    if KINDS[kind].can_mute:
        query = query.where(User.id.not_in(muted))
    db.add_all(
        Notice(user_id=user_id, kind=kind, text=text, link=link, created_at=now)
        for user_id in db.scalars(query).all()
    )


def tell_about_account(
    db: Session, user: User, text: str, now: datetime, actor: User | None
) -> None:
    notify(db, [user.id], "account", text, "/profile", now, actor=actor)


def holders(db: Session, permission: str) -> set[uuid.UUID]:
    """Active users whose roles give them this permission now."""
    return set(
        db.scalars(
            select(UserRole.user_id)
            .join(RolePermission, RolePermission.role_id == UserRole.role_id)
            .join(User, User.id == UserRole.user_id)
            .where(RolePermission.permission_key == permission, User.is_active)
        )
    )


def count_unread(db: Session, user: User) -> int:
    query = select(func.count()).where(Notice.user_id == user.id, Notice.read_at.is_(None))
    return db.scalar(query) or 0


def list_notices(db: Session, user: User, held: Collection[str], page: int) -> NoticePage:
    mine = Notice.user_id == user.id
    notices = db.scalars(
        select(Notice)
        .where(mine)
        .order_by(Notice.created_at.desc(), Notice.id)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    muted = set(db.scalars(select(MutedNotice.kind).where(MutedNotice.user_id == user.id)))
    return NoticePage(
        unread=count_unread(db, user),
        total=db.scalar(select(func.count()).where(mine)) or 0,
        page=page,
        page_size=PAGE_SIZE,
        notices=[NoticeOut.model_validate(notice) for notice in notices],
        switches=[
            NoticeSwitch(kind=key, label=kind.label, is_on=key not in muted, can_mute=kind.can_mute)
            for key, kind in KINDS.items()
            if kind.permission is None or kind.permission in held
        ],
    )


def mark_read(db: Session, user: User, notice_id: uuid.UUID | None, now: datetime) -> None:
    """One notice, or all of them. Someone else's ID simply matches nothing."""
    unread = update(Notice).where(Notice.user_id == user.id, Notice.read_at.is_(None))
    if notice_id:
        unread = unread.where(Notice.id == notice_id)
    db.execute(unread.values(read_at=now))
    db.commit()


def set_switch(db: Session, user: User, kind: str, is_on: bool) -> None:
    if kind not in KINDS:
        raise AppError(404, "kind_not_found", "This type of notice doesn't exist.")
    if not KINDS[kind].can_mute:
        raise AppError(422, "always_on", "Notices about your own account are always on.")
    # Removing first makes it safe to send the same choice twice.
    same = MutedNotice.user_id == user.id, MutedNotice.kind == kind
    db.execute(delete(MutedNotice).where(*same))
    if not is_on:
        db.add(MutedNotice(user_id=user.id, kind=kind))
    db.commit()
