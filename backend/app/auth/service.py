"""Signing in and out, and changing one's own password."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import NOT_SIGNED_IN, about_user, record
from app.auth.login_limits import lock_attempts, record_attempt, seconds_until_allowed
from app.auth.passwords import hash_password, password_matches, password_problem
from app.auth.sessions import revoke_user_sessions, start_session
from app.core.errors import AppError
from app.models import AuthSession, User
from app.notices import tell_about_account


def normalize_username(username: str) -> str:
    return username.strip().lower()


def find_user(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == normalize_username(username)))


def check_attempts_left(db: Session, username: str, client: str, now: datetime) -> None:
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


def log_in(
    db: Session, username: str, password: str, client: str, now: datetime
) -> tuple[User, str]:
    """Return the user and a new session token, or raise the same error for every wrong login."""
    username = normalize_username(username)
    check_attempts_left(db, username, client, now)

    user = find_user(db, username)
    correct = password_matches(password, user.password_hash if user else None)
    if user is None or not correct or not user.is_active or user.is_sample:
        record_attempt(db, username, client, False, now)
        if user:
            target = about_user(user)
            record(db, None, "auth.sign_in_failed", target, now, actor_label=NOT_SIGNED_IN)
        db.commit()
        raise AppError(401, "invalid_login", "The username or password is incorrect.")

    record_attempt(db, username, client, True, now)
    token = start_session(db, user, now)
    user.last_sign_in_at = now
    record(db, user, "auth.signed_in", about_user(user), now)
    db.commit()
    return user, token


def log_out(db: Session, session: AuthSession, now: datetime) -> None:
    session.revoked_at = now
    record(db, session.user, "auth.signed_out", about_user(session.user), now)
    db.commit()


def change_password(
    db: Session, user: User, current: str, new: str, client: str, now: datetime
) -> str:
    """Ends every session, including this one, and returns the token of a new one."""
    if user.is_shared:
        message = "This account is shared, so only an administrator can change its password."
        raise AppError(403, "shared_account", message)
    check_attempts_left(db, user.username, client, now)
    if not password_matches(current, user.password_hash):
        record_attempt(db, user.username, client, False, now)
        db.commit()
        raise AppError(422, "wrong_password", "The current password is incorrect.")
    problem = password_problem(new, user.username)
    if new == current:
        problem = "Choose a password that is different from the current one."
    if problem:
        raise AppError(422, "weak_password", problem)
    user.password_hash = hash_password(new)
    user.password_changed_at = now
    user.must_change_password = False
    revoke_user_sessions(db, user, now)
    token = start_session(db, user, now)
    record(db, user, "auth.password_changed", about_user(user), now)
    # Told about their own change as well, in case it was someone else at their computer.
    tell_about_account(db, user, "Your password was changed.", now, actor=None)
    db.commit()
    return token
