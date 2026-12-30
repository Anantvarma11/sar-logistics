"""Server-side sessions. The browser holds a random token and the database holds only its hash."""

import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import AuthSession, User

SESSION_LIFETIME = timedelta(hours=12)
IDLE_LIMIT = timedelta(hours=2)
LAST_SEEN_INTERVAL = timedelta(minutes=5)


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
            expires_at=now + SESSION_LIFETIME,
        )
    )
    return token


def find_valid_session(db: Session, token: str, now: datetime) -> AuthSession | None:
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    if (
        session is None
        or session.revoked_at is not None
        or now >= session.expires_at
        or now - session.last_seen_at >= IDLE_LIMIT
        or not session.user.is_active
    ):
        return None
    if now - session.last_seen_at >= LAST_SEEN_INTERVAL:
        session.last_seen_at = now
        db.commit()
    return session


def is_live(now: datetime):
    """The same limits as find_valid_session, for queries about many sessions."""
    return (
        AuthSession.revoked_at.is_(None)
        & (AuthSession.expires_at > now)
        & (AuthSession.last_seen_at > now - IDLE_LIMIT)
    )


def revoke_user_sessions(
    db: Session, user: User, now: datetime, keep: AuthSession | None = None
) -> int:
    """Returns how many of the ended sessions were still usable."""
    ending = AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)
    if keep:
        ending = (*ending, AuthSession.id != keep.id)
    live = db.scalar(select(func.count()).select_from(AuthSession).where(*ending, is_live(now)))
    db.execute(update(AuthSession).where(*ending).values(revoked_at=now))
    return live or 0
