"""Login, logout and the signed-in user."""

import uuid

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentSession, CurrentUser
from app.auth.login_limits import client_key
from app.auth.service import log_in
from app.auth.sessions import SESSION_LIFETIME
from app.core.clock import Now
from app.core.database import Db
from app.core.settings import get_settings
from app.models import User
from app.reporting.batches import default_batch_id

public_router = APIRouter(prefix="/auth")
router = APIRouter(prefix="/auth")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class SignedInUser(BaseModel):
    display_name: str
    default_batch_id: uuid.UUID | None  # the shared dataset, once it is loaded


def describe(db: Session, user: User) -> SignedInUser:
    return SignedInUser(display_name=user.display_name, default_batch_id=default_batch_id(db))


@public_router.post("/login")
def login(
    body: LoginRequest, request: Request, response: Response, db: Db, now: Now
) -> SignedInUser:
    user, token = log_in(db, body.username, body.password, client_key(request), now)
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
    )
    return describe(db, user)


@router.post("/logout", status_code=204)
def logout(session: CurrentSession, response: Response, db: Db, now: Now) -> None:
    session.revoked_at = now
    db.commit()
    settings = get_settings()
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
    )


@router.get("/me")
def me(user: CurrentUser, db: Db) -> SignedInUser:
    return describe(db, user)
