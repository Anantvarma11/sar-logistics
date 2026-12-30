"""Login, logout, the signed-in user, and changing one's own password."""

import uuid

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.access.checks import own_account_before_password_change, permissions_of
from app.access.permissions import PERMISSIONS
from app.access.users import roles_of
from app.auth.dependencies import CurrentSession, CurrentUser
from app.auth.login_limits import client_key
from app.auth.service import change_password, log_in, log_out
from app.auth.sessions import SESSION_LIFETIME
from app.core.clock import Now
from app.core.database import Db
from app.core.settings import get_settings
from app.models import User
from app.reporting.batches import default_batch_id

public_router = APIRouter(prefix="/auth")
router = APIRouter(prefix="/auth", dependencies=[own_account_before_password_change])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class RoleName(BaseModel):
    id: uuid.UUID
    name: str


class SignedInUser(BaseModel):
    username: str
    display_name: str
    roles: list[RoleName]
    permissions: list[str]
    is_shared: bool
    must_change_password: bool
    default_batch_id: uuid.UUID | None  # the shared dataset, if the user can open one


def describe(db: Session, user: User) -> SignedInUser:
    """What the website needs to show the right pages. The API checks every request by itself."""
    held = permissions_of(db, user.id)
    return SignedInUser(
        username=user.username,
        display_name=user.display_name,
        roles=[RoleName(id=role.id, name=role.name) for role in roles_of(db, user.id)],
        permissions=[key for key in PERMISSIONS if key in held],
        is_shared=user.is_shared,
        must_change_password=user.must_change_password,
        default_batch_id=default_batch_id(db, user),
    )


def set_session_cookie(response: Response, token: str) -> None:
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


@public_router.post("/login")
def login(
    body: LoginRequest, request: Request, response: Response, db: Db, now: Now
) -> SignedInUser:
    user, token = log_in(db, body.username, body.password, client_key(request), now)
    set_session_cookie(response, token)
    return describe(db, user)


@router.post("/logout", status_code=204)
def logout(session: CurrentSession, response: Response, db: Db, now: Now) -> None:
    log_out(db, session, now)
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


@router.post("/password")
def password(
    body: PasswordChange,
    user: CurrentUser,
    request: Request,
    response: Response,
    db: Db,
    now: Now,
) -> SignedInUser:
    current, new = body.current_password, body.new_password
    token = change_password(db, user, current, new, client_key(request), now)
    set_session_cookie(response, token)
    return describe(db, user)
