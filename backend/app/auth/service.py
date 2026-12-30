"""Signing in."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.login_limits import lock_attempts, record_attempt, seconds_until_allowed
from app.auth.passwords import password_matches
from app.auth.sessions import start_session
from app.core.errors import AppError
from app.models import User


def normalize_username(username: str) -> str:
    return username.strip().lower()


def find_user(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == normalize_username(username)))


def log_in(
    db: Session, username: str, password: str, client: str, now: datetime
) -> tuple[User, str]:
    """Return the user and a new session token, or raise the same error for every wrong login."""
    username = normalize_username(username)
    lock_attempts(db, username, client)
    wait = seconds_until_allowed(db, username, client, now)
    if wait:
        raise AppError(
            429,
            "too_many_attempts",
            "Too many failed attempts. Please wait and try again.",
            {"retry_after_seconds": wait},
            {"Retry-After": str(wait)},
        )

    user = find_user(db, username)
    correct = password_matches(password, user.password_hash if user else None)
    if user is None or not correct or not user.is_active:
        record_attempt(db, username, client, False, now)
        db.commit()
        raise AppError(401, "invalid_login", "The username or password is incorrect.")

    record_attempt(db, username, client, True, now)
    token = start_session(db, user, now)
    db.commit()
    return user, token
