"""The check that protects every private endpoint."""

from typing import Annotated

from fastapi import Depends, Request

from app.auth.sessions import find_valid_session
from app.core.clock import Now
from app.core.database import Db
from app.core.errors import AppError
from app.core.settings import get_settings
from app.models import AuthSession, User


def require_session(request: Request, db: Db, now: Now) -> AuthSession:
    token = request.cookies.get(get_settings().session_cookie_name)
    session = find_valid_session(db, token, now) if token else None
    if session is None:
        raise AppError(401, "not_signed_in", "Please sign in.")
    return session


CurrentSession = Annotated[AuthSession, Depends(require_session)]


def require_user(session: CurrentSession) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(require_user)]
