"""Reads users and roles for the settings pages. Nothing here changes anything."""

import uuid
from collections import defaultdict
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.access.permissions import BUILT_IN_ROLES, PERMISSIONS, is_administrative
from app.access.rules import check_can_control
from app.access.schemas import (
    EventOut,
    HeldPermission,
    NamedId,
    PermissionOut,
    RoleList,
    RoleOut,
    UserDetail,
    UserList,
    UserRow,
)
from app.access.users import get_user, permissions_in, roles_of
from app.auth.sessions import is_live
from app.core.errors import AppError
from app.models import AuditEvent, AuthSession, BusinessUnit, Role, RolePermission, User, UserRole
from app.org.projects import openable_names

RECENT_EVENTS = 10
ROW = [name for name in UserRow.model_fields if name != "roles"]


def list_users(db: Session) -> UserList:
    roles: dict[uuid.UUID, list[NamedId]] = defaultdict(list)
    for user_id, role in db.execute(
        select(UserRole.user_id, Role)
        .join(Role, Role.id == UserRole.role_id)
        .order_by(func.lower(Role.name))
    ):
        roles[user_id].append(NamedId(id=role.id, name=role.name))
    users = db.scalars(select(User).order_by(func.lower(User.display_name), User.username))
    return UserList(users=[user_row(user, roles[user.id]) for user in users])


def user_row(user: User, roles: list[NamedId]) -> UserRow:
    return UserRow(**{name: getattr(user, name) for name in ROW}, roles=roles)


def held_permissions(db: Session, user_id: uuid.UUID) -> list[HeldPermission]:
    """Each permission once, with every role that gives it."""
    sources: dict[str, list[str]] = defaultdict(list)
    for role in roles_of(db, user_id):
        for key in permissions_in(db, [role]):
            sources[key].append(role.name)
    return [
        HeldPermission(key=key, area=p.area, label=p.label, from_roles=sources[key])
        for key, p in PERMISSIONS.items()
        if key in sources
    ]


def events_about(db: Session, user_id: uuid.UUID, limit: int, offset: int = 0) -> list[EventOut]:
    """What the user did, and what was done to their account."""
    query = (
        select(AuditEvent)
        .where(is_about(user_id))
        .order_by(AuditEvent.occurred_at.desc(), AuditEvent.id)
        .limit(limit)
        .offset(offset)
    )
    return [EventOut.model_validate(event) for event in db.scalars(query)]


def is_about(user_id: uuid.UUID):
    on_account = and_(AuditEvent.target_type == "user", AuditEvent.target_id == user_id)
    return or_(AuditEvent.actor_user_id == user_id, on_account)


def user_detail(
    db: Session, viewer: User, held: Collection[str], user_id: uuid.UUID, now: datetime
) -> UserDetail:
    user = get_user(db, user_id)
    can_manage = "users.manage" in held
    roles = [NamedId(id=role.id, name=role.name) for role in roles_of(db, user.id)]
    sessions = select(func.count()).select_from(AuthSession)
    unit = db.get(BusinessUnit, user.business_unit_id) if user.business_unit_id else None
    return UserDetail(
        **vars(user_row(user, roles)),
        created_at=user.created_at,
        must_change_password=user.must_change_password,
        permissions=held_permissions(db, user.id),
        active_sessions=db.scalar(sessions.where(AuthSession.user_id == user.id, is_live(db, now))),
        events=events_about(db, user.id, RECENT_EVENTS),
        contact_email=user.contact_email if can_manage or viewer.id == user.id else None,
        can_see_email=can_manage or viewer.id == user.id,
        business_unit=NamedId(id=unit.id, name=unit.name) if unit else None,
        projects=openable_names(db, user.id),
        locked_because=why_locked(db, viewer, can_manage, user),
    )


def why_locked(db: Session, viewer: User, can_manage: bool, user: User) -> str | None:
    if not can_manage:
        return "View only"
    if viewer.id == user.id:
        return "This is your own account. Another administrator has to change it."
    try:
        check_can_control(db, viewer, user)
    except AppError as problem:
        return problem.message
    return None


def list_roles(db: Session) -> RoleList:
    permissions: dict[uuid.UUID, set[str]] = defaultdict(set)
    for role_id, key in db.execute(select(RolePermission.role_id, RolePermission.permission_key)):
        permissions[role_id].add(key)
    counts = dict(
        db.execute(select(UserRole.role_id, func.count()).group_by(UserRole.role_id)).all()
    )
    built_in = list(BUILT_IN_ROLES)
    roles = sorted(
        db.scalars(select(Role)),
        key=lambda r: (built_in.index(r.key) if r.is_system else len(built_in), r.name.lower()),
    )
    return RoleList(
        roles=[
            RoleOut(
                id=role.id,
                name=role.name,
                description=role.description,
                is_system=role.is_system,
                permissions=[key for key in PERMISSIONS if key in permissions[role.id]],
                users=counts.get(role.id, 0),
            )
            for role in roles
        ],
        permissions=[
            PermissionOut(
                key=key, area=p.area, label=p.label, administrative=is_administrative(key)
            )
            for key, p in PERMISSIONS.items()
        ],
    )
