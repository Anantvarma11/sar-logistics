"""The signed-in user's own notices."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app import notices
from app.access.checks import Permissions, own_account
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.notices import NoticePage

router = APIRouter(prefix="/notices", dependencies=[own_account])


class Unread(BaseModel):
    unread: int


class MarkRead(BaseModel):
    id: uuid.UUID | None = None  # all of them when empty


class Switch(BaseModel):
    is_on: bool


@router.get("")
def my_notices(
    user: CurrentUser, held: Permissions, db: Db, page: Annotated[int, Query(ge=1, le=10_000)] = 1
) -> NoticePage:
    return notices.list_notices(db, user, held, page)


@router.get("/unread")
def unread(user: CurrentUser, db: Db) -> Unread:
    return Unread(unread=notices.count_unread(db, user))


@router.post("/read", status_code=204)
def mark_read(user: CurrentUser, db: Db, now: Now, form: MarkRead) -> None:
    notices.mark_read(db, user, form.id, now)


@router.put("/switches/{kind}", status_code=204)
def set_switch(kind: str, user: CurrentUser, db: Db, form: Switch) -> None:
    notices.set_switch(db, user, kind, form.is_on)
