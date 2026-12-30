"""Access requests. Everyone can ask and see their own. Deciding needs a permission."""

import uuid

from fastapi import APIRouter

from app.access import requests
from app.access.checks import Permissions, own_account, require_permission
from app.access.schemas import (
    AccessRequestList,
    Approval,
    Rejection,
    RequestableRole,
    RequestInput,
)
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db

router = APIRouter(prefix="/access/requests")
decide = require_permission("requests.decide")


@router.get("", dependencies=[own_account])
def all_requests(
    user: CurrentUser, held: Permissions, db: Db, mine: bool = False
) -> AccessRequestList:
    return requests.list_requests(db, user, held, only_mine=mine)


@router.get("/roles", dependencies=[own_account])
def roles_to_request(user: CurrentUser, db: Db) -> list[RequestableRole]:
    return requests.requestable_roles(db, user)


@router.post("", status_code=201, dependencies=[own_account])
def new_request(
    user: CurrentUser, held: Permissions, db: Db, now: Now, form: RequestInput
) -> AccessRequestList:
    requests.request_role(db, user, form.role_id, form.reason, now)
    return requests.list_requests(db, user, held, only_mine=True)


@router.post("/{request_id}/start", status_code=204, dependencies=[decide])
def start_review(request_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now) -> None:
    requests.start_review(db, actor, request_id, now)


@router.post("/{request_id}/approve", status_code=204, dependencies=[decide])
def approve(request_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now, form: Approval) -> None:
    requests.approve(db, actor, request_id, form.note, now)


@router.post("/{request_id}/reject", status_code=204, dependencies=[decide])
def reject(request_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now, form: Rejection) -> None:
    requests.reject(db, actor, request_id, form.note, now)
