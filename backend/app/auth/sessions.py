"""Server-side sessions. The browser holds a random token and the database holds only its hash."""

import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import AuthSession, SessionLimits, User

LONGEST_SESSION = timedelta(hours=12)  # only for the cookie. The server applies the real limits.
LAST_SEEN_INTERVAL = timedelta(minutes=1)


def get_limits(db: Session) -> tuple[timedelta, timedelta]:
    """How long a session may be unused, and how long it may last in total."""
    limits = db.get_one(SessionLimits, 1)
    return timedelta(minutes=limits.idle_minutes), timedelta(hours=limits.total_hours)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User, now: datetime) -> str:
    """Create a session and return its token, which is never stored or logged."""
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            created_at=now,
            last_seen_at=now,
            expires_at=now + get_limits(db)[1],
        )
    )
    return token


def find_valid_session(db: Session, token: str, now: datetime) -> AuthSession | None:
    """The limits are read on every request, so a stricter one also ends older sessions."""
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    idle, total = get_limits(db)
    if (
        session is None
        or session.revoked_at is not None
        or now >= session.expires_at
        or now - session.created_at >= total
        or now - session.last_seen_at >= idle
        or not session.user.is_active
    ):
        return None
    if now - session.last_seen_at >= LAST_SEEN_INTERVAL:
        session.last_seen_at = now
        db.commit()
    return session


def is_live(db: Session, now: datetime):
    """The same limits as find_valid_session, for queries about many sessions."""
    idle, total = get_limits(db)
    return (
        AuthSession.revoked_at.is_(None)
        & (AuthSession.expires_at > now)
        & (AuthSession.created_at > now - total)
        & (AuthSession.last_seen_at > now - idle)
    )


def revoke_user_sessions(
    db: Session, user: User, now: datetime, keep: AuthSession | None = None
) -> int:
    """Returns how many of the ended sessions were still usable."""
    ending = AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)
    if keep:
        ending = (*ending, AuthSession.id != keep.id)
    live = db.scalar(select(func.count()).select_from(AuthSession).where(*ending, is_live(db, now)))
    db.execute(update(AuthSession).where(*ending).values(revoked_at=now))
    return live or 0
