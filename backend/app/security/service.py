"""Session limits, the SSO draft, what is true about signing in, and the audit history.

The draft is only saved text. Nothing here or anywhere else in the app contacts an address in it.
"""

import uuid
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.access.schemas import EventOut, NamedId
from app.access.views import is_about
from app.audit import record
from app.auth.login_limits import MAX_FAILURES, WINDOW
from app.auth.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH
from app.auth.sessions import is_live
from app.core.clock import INDIA
from app.models import AuditEvent, AuthSession, SessionLimits, SsoDraft, User
from app.security.schemas import (
    DraftForm,
    DraftOut,
    HistoryPage,
    LimitsForm,
    LimitsOut,
    SecuritySettings,
    SignInFacts,
    SignInUser,
)

PAGE_SIZE = 25


def describe(db: Session, row: SessionLimits | SsoDraft, shape: type):
    person = db.get(User, row.updated_by_user_id) if row.updated_by_user_id else None
    values = {name: getattr(row, name) for name in shape.model_fields if name != "updated_by"}
    return shape(**values, updated_by=person.display_name if person else None)


def get_settings(db: Session) -> SecuritySettings:
    return SecuritySettings(
        limits=describe(db, db.get_one(SessionLimits, 1), LimitsOut),
        draft=describe(db, db.get_one(SsoDraft, 1), DraftOut),
    )


def save(
    db: Session, actor: User, row: SessionLimits | SsoDraft, form: LimitsForm | DraftForm, now
) -> list[str]:
    """Returns the names of the fields that changed."""
    changed = [name for name, value in form if getattr(row, name) != value]
    for name in changed:
        setattr(row, name, getattr(form, name))
    if changed:
        row.updated_at, row.updated_by_user_id = now, actor.id
    return changed


def save_limits(db: Session, actor: User, form: LimitsForm, now: datetime) -> None:
    """Every session is checked against these on its next request, also those that exist now."""
    row = db.get_one(SessionLimits, 1, with_for_update=True)
    before = {"idle_minutes": row.idle_minutes, "total_hours": row.total_hours}
    if changed := save(db, actor, row, form, now):
        details = {name: {"from": before[name], "to": getattr(row, name)} for name in changed}
        target = ("security", None, "Session limits")
        record(db, actor, "security.limits_changed", target, now, details)
    db.commit()


def save_draft(db: Session, actor: User, form: DraftForm, now: datetime) -> None:
    row = db.get_one(SsoDraft, 1, with_for_update=True)
    if changed := save(db, actor, row, form, now):
        target = ("security", None, "SSO setup draft")
        record(db, actor, "security.sso_draft_changed", target, now, {"changed": changed})
    db.commit()


def sign_in_facts(db: Session, now: datetime) -> SignInFacts:
    live = (
        select(AuthSession.user_id, func.count().label("sessions"))
        .where(is_live(db, now))
        .group_by(AuthSession.user_id)
        .subquery()
    )
    users = db.execute(
        select(User, func.coalesce(live.c.sessions, 0))
        .outerjoin(live, live.c.user_id == User.id)
        .order_by(func.lower(User.display_name), User.username)
    )
    names = [name for name in SignInUser.model_fields if name != "active_sessions"]
    return SignInFacts(
        password_sign_in=True,
        company_sign_in=False,  # the app has no code for it
        shortest_password=MIN_PASSWORD_LENGTH,
        longest_password=MAX_PASSWORD_LENGTH,
        failures_allowed=MAX_FAILURES,
        failure_minutes=int(WINDOW.total_seconds() // 60),
        limits=describe(db, db.get_one(SessionLimits, 1), LimitsOut),
        users=[
            SignInUser(**{name: getattr(user, name) for name in names}, active_sessions=sessions)
            for user, sessions in users
        ],
    )


def start_of(day: date) -> datetime:
    return datetime.combine(day, time(), INDIA)


def get_history(
    db: Session,
    person: uuid.UUID | None,
    action: str | None,
    first_day: date | None,
    last_day: date | None,
    page: int,
) -> HistoryPage:
    """Days are days in India. A person's events are what they did and what was done to them."""
    wanted = []
    if person:
        wanted.append(is_about(person))
    if action:
        wanted.append(AuditEvent.action == action)
    if first_day:
        wanted.append(AuditEvent.occurred_at >= start_of(first_day))
    if last_day:
        wanted.append(AuditEvent.occurred_at < start_of(last_day + timedelta(days=1)))
    events = db.scalars(
        select(AuditEvent)
        .where(*wanted)
        .order_by(AuditEvent.occurred_at.desc(), AuditEvent.id)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    people = db.execute(
        select(User.id, User.display_name, User.username).order_by(
            func.lower(User.display_name), User.username
        )
    )
    return HistoryPage(
        total=db.scalar(select(func.count()).select_from(AuditEvent).where(*wanted)) or 0,
        page=page,
        page_size=PAGE_SIZE,
        recorded_since=db.scalar(select(func.min(AuditEvent.occurred_at))),
        events=[EventOut.model_validate(event) for event in events],
        people=[NamedId(id=id, name=f"{name} ({username})") for id, name, username in people],
        actions=list(db.scalars(select(AuditEvent.action).distinct().order_by(AuditEvent.action))),
    )
