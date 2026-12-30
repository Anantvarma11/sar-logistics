"""What people can see and change about their own account."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.access.schemas import ActivityPage, NamedId, Profile
from app.access.users import roles_of, save_details
from app.access.views import events_about, held_permissions, is_about
from app.audit import about_user, record
from app.auth.sessions import is_live, revoke_user_sessions
from app.core.errors import AppError
from app.models import AuditEvent, AuthSession, User

PAGE_SIZE = 20


def check_not_shared(user: User) -> None:
    if user.is_shared:
        message = (
            "This account is shared, so its details and password can only be changed by an "
            "administrator."
        )
        raise AppError(403, "shared_account", message)


def get_profile(db: Session, session: AuthSession, now: datetime) -> Profile:
    user = session.user
    others = select(func.count()).select_from(AuthSession)
    others = others.where(
        AuthSession.user_id == user.id, AuthSession.id != session.id, is_live(db, now)
    )
    return Profile(
        username=user.username,
        display_name=user.display_name,
        job_title=user.job_title,
        contact_email=user.contact_email,
        roles=[NamedId(id=role.id, name=role.name) for role in roles_of(db, user.id)],
        is_shared=user.is_shared,
        created_at=user.created_at,
        last_sign_in_at=user.last_sign_in_at,
        other_sessions=db.scalar(others),
        permissions=held_permissions(db, user.id),
    )


def edit_profile(db: Session, user: User, changes: dict[str, str | None], now: datetime) -> None:
    check_not_shared(user)
    save_details(db, user, user, changes, now)
    db.commit()


def end_other_sessions(db: Session, session: AuthSession, now: datetime) -> int:
    check_not_shared(session.user)
    ended = revoke_user_sessions(db, session.user, now, keep=session)
    target = about_user(session.user)
    record(db, session.user, "auth.other_sessions_ended", target, now, {"sessions": ended})
    db.commit()
    return ended


def get_activity(db: Session, user: User, page: int) -> ActivityPage:
    count = select(func.count()).select_from(AuditEvent).where(is_about(user.id))
    return ActivityPage(
        total=db.scalar(count),
        page=page,
        page_size=PAGE_SIZE,
        recorded_since=db.scalar(select(func.min(AuditEvent.occurred_at))),
        events=events_about(db, user.id, PAGE_SIZE, (page - 1) * PAGE_SIZE),
    )
