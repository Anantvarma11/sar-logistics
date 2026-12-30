"""Requests for access: anyone can ask, and someone else decides.

Pending -> In Progress -> Approved or Rejected. Each move is one UPDATE that names the status it
expects, so when two people act at once only the first one succeeds.
"""

import uuid
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import exists, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.access.checks import permissions_of
from app.access.permissions import PERMISSIONS
from app.access.rules import check_not_self, check_shared_account, lock_access, refusal
from app.access.schemas import (
    AccessRequestList,
    AccessRequestOut,
    RequestableProject,
    RequestableRole,
    RequestOptions,
)
from app.access.users import change_roles, get_user, permissions_in, roles_of
from app.audit import record
from app.core.errors import AppError
from app.models import AccessRequest, Project, Role, User
from app.notices import holders, notify
from app.org.projects import can_open, give_access

PAGE = "/settings/access/requests"
OPEN = ("pending", "in_progress")
WORDS = {
    "pending": "Pending",
    "in_progress": "In Progress",
    "approved": "Approved",
    "rejected": "Rejected",
}


def get_request(db: Session, request_id: uuid.UUID) -> AccessRequest:
    request = db.get(AccessRequest, request_id, populate_existing=True)
    if request is None:
        raise AppError(404, "request_not_found", "This request doesn't exist.")
    return request


def about(request: AccessRequest) -> tuple[str, uuid.UUID, str]:
    """The reason and the note are messages, so they never go into the audit history."""
    return ("access_request", request.id, request.target_name)


def why_not(db: Session, user: User, target: Role | Project) -> str | None:
    """Why this user can't ask for this role or project, or None when they can."""
    problem = why_not_role(db, user, target) if isinstance(target, Role) else None
    if isinstance(target, Project) and can_open(db, user.id, target.id):
        problem = "You can already open this project."
    if problem is None and has_open_request(db, target, user):
        return "You already have an open request for this."
    return problem


def why_not_role(db: Session, user: User, role: Role) -> str | None:
    if role.id in {held.id for held in roles_of(db, user.id)}:
        return "You already have this role."
    try:
        check_shared_account(user, permissions_in(db, [role]))
    except AppError as problem:
        return problem.message
    return None


def has_open_request(db: Session, target: Role | Project, user: User | None = None) -> bool:
    column = AccessRequest.role_id if isinstance(target, Role) else AccessRequest.project_id
    found = exists().where(column == target.id, AccessRequest.status.in_(OPEN))
    if user:
        found = found.where(AccessRequest.requester_user_id == user.id)
    return bool(db.scalar(select(found)))


def request_options(db: Session, user: User) -> RequestOptions:
    """Everyone may see what each role allows, because they have to choose one to ask for."""
    projects = [
        RequestableProject(
            id=project.id,
            name=project.name,
            description=project.description,
            blocked_because=why_not(db, user, project),
        )
        for project in db.scalars(select(Project).where(Project.is_active).order_by(Project.name))
    ]
    roles = []
    for role in db.scalars(select(Role).order_by(Role.is_system.desc(), Role.name)):
        keys = permissions_in(db, [role])
        allows = [permission.label for key, permission in PERMISSIONS.items() if key in keys]
        roles.append(
            RequestableRole(
                id=role.id,
                name=role.name,
                description=role.description,
                allows=allows,
                blocked_because=why_not(db, user, role),
            )
        )
    return RequestOptions(roles=roles, projects=projects)


def request_access(
    db: Session, user: User, target: Role | Project | None, reason: str, now: datetime
) -> AccessRequest:
    if target is None or (isinstance(target, Project) and not target.is_active):
        raise AppError(422, "unknown_target", "This role or project doesn't exist any more.")
    if problem := why_not(db, user, target):
        raise AppError(409, "cannot_request", problem)
    request = AccessRequest(
        requester_user_id=user.id,
        kind="role" if isinstance(target, Role) else "project",
        role_id=target.id if isinstance(target, Role) else None,
        project_id=target.id if isinstance(target, Project) else None,
        target_name=target.name,
        reason=reason,
        status="pending",
        created_at=now,
    )
    db.add(request)
    try:
        db.flush()
    except IntegrityError as exc:  # the same request was sent twice at the same moment
        db.rollback()
        message = "You already have an open request for this."
        raise AppError(409, "cannot_request", message) from exc
    record(db, user, "request.created", about(request), now, {"kind": request.kind})
    text = f"{user.display_name} asks for the {request.target_name} {request.kind}."
    deciders = holders(db, "requests.decide")
    notify(db, deciders, "request_to_decide", text, PAGE, now, actor=user)
    db.commit()
    return request


def start_review(db: Session, actor: User, request_id: uuid.UUID, now: datetime) -> None:
    move(db, actor, request_id, "pending", "in_progress", now, started_at=now)
    db.commit()


def reject(db: Session, actor: User, request_id: uuid.UUID, note: str, now: datetime) -> None:
    move(db, actor, request_id, "in_progress", "rejected", now, decided_at=now, decision_note=note)
    db.commit()


def approve(
    db: Session, actor: User, request_id: uuid.UUID, note: str | None, now: datetime
) -> None:
    """The new access and the decision are saved together, or neither is."""
    lock_access(db)
    request = move(
        db, actor, request_id, "in_progress", "approved", now, decided_at=now, decision_note=note
    )
    requester = get_user(db, request.requester_user_id)
    if not requester.is_active:
        raise refusal("This person's account is deactivated. Reactivate it first.")
    if request.kind == "role":
        give_role(db, actor, requester, request.role_id, now)
    else:
        give_project(db, actor, requester, request.project_id, now)
    db.commit()


def give_role(db: Session, actor: User, requester: User, role_id: uuid.UUID, now: datetime) -> None:
    if "users.manage" not in permissions_of(db, actor.id):
        label = PERMISSIONS["users.manage"].label
        message = f"Approving a role also needs this permission: {label}."
        raise AppError(403, "forbidden", message, {"permission": "users.manage"})
    held = [role.id for role in roles_of(db, requester.id)]
    change_roles(db, actor, requester, [*held, role_id], now)


def give_project(
    db: Session, actor: User, requester: User, project_id: uuid.UUID, now: datetime
) -> None:
    project = db.get(Project, project_id, populate_existing=True)
    if not project.is_active:
        raise refusal("This project is deactivated, so nobody can open it.")
    if not can_open(db, actor.id, project.id):
        raise refusal("You can't open this project yourself, so someone else has to approve it.")
    give_access(db, actor, project, requester, now)


def move(
    db: Session,
    actor: User,
    request_id: uuid.UUID,
    old: str,
    new: str,
    now: datetime,
    **values: object,
) -> AccessRequest:
    """The caller commits. An error after this point undoes the move as well."""
    request = get_request(db, request_id)
    check_not_self(actor, request.requester_user_id, "decide your own request")
    moved = db.execute(
        update(AccessRequest)
        .where(AccessRequest.id == request_id, AccessRequest.status == old)
        .values(status=new, handled_by_user_id=actor.id, **values)
    )
    request = get_request(db, request_id)
    if moved.rowcount == 0:
        message = f"This request is {WORDS[request.status]}, so it can't become {WORDS[new]}."
        raise AppError(409, "request_changed", message, {"status": request.status})
    record(db, actor, f"request.{new}", about(request), now, {"from": old, "to": new})
    text = f"Your request for the {request.target_name} {request.kind} is {WORDS[new]}."
    notify(db, [request.requester_user_id], "my_request", text, f"{PAGE}?tab={new}", now)
    return request


def waits_for(user: User, held: Collection[str], request: AccessRequest) -> bool:
    """Nobody has taken it, or this user has."""
    is_free = request.status == "pending"
    is_theirs = request.status == "in_progress" and request.handled_by_user_id == user.id
    return (
        "requests.decide" in held
        and request.requester_user_id != user.id
        and (is_free or is_theirs)
    )


def list_requests(
    db: Session, user: User, held: Collection[str], only_mine: bool = False
) -> AccessRequestList:
    """Everyone sees their own. People who look after access see all of them."""
    requester, handler = aliased(User), aliased(User)
    query = (
        select(AccessRequest, requester, handler)
        .join(requester, requester.id == AccessRequest.requester_user_id)
        .outerjoin(handler, handler.id == AccessRequest.handled_by_user_id)
        .order_by(AccessRequest.created_at.desc(), AccessRequest.id)
    )
    sees_all = not only_mine and not {"access.view", "requests.decide"}.isdisjoint(held)
    if not sees_all:
        query = query.where(AccessRequest.requester_user_id == user.id)
    requests = [
        AccessRequestOut(
            id=request.id,
            requester_name=asker.display_name,
            is_mine=asker.id == user.id,
            is_sample=asker.is_sample,
            kind=request.kind,
            target_name=request.target_name,
            reason=request.reason,
            status=request.status,
            handled_by=handled_by.display_name if handled_by else None,
            decision_note=request.decision_note,
            created_at=request.created_at,
            started_at=request.started_at,
            decided_at=request.decided_at,
            waits_for_me=waits_for(user, held, request),
            can_decide=(
                "requests.decide" in held and asker.id != user.id and request.status in OPEN
            ),
        )
        for request, asker, handled_by in db.execute(query)
    ]
    return AccessRequestList(sees_all=sees_all, requests=requests)


def count_waiting(db: Session, user: User, held: Collection[str]) -> int:
    return sum(request.waits_for_me for request in list_requests(db, user, held).requests)
