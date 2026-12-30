"""Limits repeated failed logins, counted in Postgres because server instances share no memory."""

import hashlib
import math
from datetime import datetime, timedelta

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.models import LoginAttempt

MAX_FAILURES = 5
WINDOW = timedelta(minutes=15)


def client_key(request: Request) -> str:
    """A hash of the visitor's address, so the address itself is never stored."""
    address = request.client.host if request.client else "unknown"
    if get_settings().is_production:
        # The host sets this header itself. Locally it could be forged, so it is ignored there.
        address = request.headers.get("x-vercel-forwarded-for", address)
    return hashlib.sha256(address.encode()).hexdigest()


def lock_attempts(db: Session, username: str, client: str) -> None:
    """Make simultaneous attempts wait their turn, so a burst can't slip past the limit."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"{username}|{client}", 0))))


def seconds_until_allowed(db: Session, username: str, client: str, now: datetime) -> int:
    """0 when another attempt is allowed. A stranger elsewhere can't lock this client out."""
    recent_failures = db.scalars(
        select(LoginAttempt.attempted_at)
        .where(
            LoginAttempt.username == username,
            LoginAttempt.client_key == client,
            LoginAttempt.succeeded.is_(False),
            LoginAttempt.attempted_at > now - WINDOW,
        )
        .order_by(LoginAttempt.attempted_at.desc())
        .limit(MAX_FAILURES)
    ).all()
    if len(recent_failures) < MAX_FAILURES:
        return 0
    return max(1, math.ceil((recent_failures[-1] + WINDOW - now).total_seconds()))


def record_attempt(db: Session, username: str, client: str, succeeded: bool, now: datetime) -> None:
    db.add(
        LoginAttempt(username=username, client_key=client, succeeded=succeeded, attempted_at=now)
    )
