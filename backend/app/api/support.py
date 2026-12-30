"""Support requests, answered inside the app. No email is sent and no help desk is connected."""

import uuid

from fastapi import APIRouter

from app.access.checks import Permissions, own_account, require_permission
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.support import service
from app.support.schemas import MessageInput, SupportDetail, SupportInput, SupportList

router = APIRouter(prefix="/support")
manage = require_permission("support.manage")


@router.get("", dependencies=[own_account])
def all_requests(user: CurrentUser, held: Permissions, db: Db) -> SupportList:
    return service.list_requests(db, user, held)


@router.post("", status_code=201, dependencies=[own_account])
def new_request(
    user: CurrentUser, held: Permissions, db: Db, now: Now, form: SupportInput
) -> SupportDetail:
    request = service.create_request(db, user, form, now)
    return service.get_detail(db, user, held, request.id)


@router.get("/{request_id}", dependencies=[own_account])
def one_request(
    request_id: uuid.UUID, user: CurrentUser, held: Permissions, db: Db
) -> SupportDetail:
    return service.get_detail(db, user, held, request_id)


@router.post("/{request_id}/messages", dependencies=[own_account])
def reply(
    request_id: uuid.UUID,
    user: CurrentUser,
    held: Permissions,
    db: Db,
    now: Now,
    form: MessageInput,
) -> SupportDetail:
    service.reply(db, user, held, request_id, form.message, now)
    return service.get_detail(db, user, held, request_id)


@router.post("/{request_id}/start", dependencies=[manage])
def start(
    request_id: uuid.UUID, user: CurrentUser, held: Permissions, db: Db, now: Now
) -> SupportDetail:
    service.start(db, user, held, request_id, now)
    return service.get_detail(db, user, held, request_id)


@router.post("/{request_id}/resolve", dependencies=[manage])
def resolve(
    request_id: uuid.UUID, user: CurrentUser, held: Permissions, db: Db, now: Now
) -> SupportDetail:
    service.resolve(db, user, held, request_id, now)
    return service.get_detail(db, user, held, request_id)


@router.post("/{request_id}/reopen", dependencies=[own_account])
def reopen(
    request_id: uuid.UUID,
    user: CurrentUser,
    held: Permissions,
    db: Db,
    now: Now,
    form: MessageInput,
) -> SupportDetail:
    service.reopen(db, user, held, request_id, form.message, now)
    return service.get_detail(db, user, held, request_id)
