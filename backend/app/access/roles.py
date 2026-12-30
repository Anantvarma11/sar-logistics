"""Custom roles. The built-in ones can't be changed."""

import uuid
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.access.checks import permissions_of
from app.access.requests import has_open_request
from app.access.rules import (
    check_can_give,
    check_shared_account,
    describe,
    lock_access,
    refusal,
)
from app.access.users import permissions_in
from app.audit import record
from app.core.errors import AppError
from app.models import Role, RolePermission, User, UserRole


def get_role(db: Session, role_id: uuid.UUID) -> Role:
    role = db.get(Role, role_id, populate_existing=True)
    if role is None:
        raise AppError(404, "role_not_found", "This role doesn't exist.")
    return role


def holders_of(db: Session, role: Role) -> list[User]:
    held = select(UserRole.user_id).where(UserRole.role_id == role.id)
    return list(db.scalars(select(User).where(User.id.in_(held)).order_by(User.display_name)))


def check_name_is_free(db: Session, name: str, role: Role | None = None) -> None:
    taken = db.scalar(select(Role).where(func.lower(Role.name) == name.lower()))
    if taken and (role is None or taken.id != role.id):
        raise AppError(409, "role_name_taken", "Another role already has this name.")


def about(role: Role) -> tuple[str, uuid.UUID, str]:
    return ("role", role.id, role.name)


def add_role(
    db: Session,
    actor: User,
    name: str,
    description: str,
    permissions: Collection[str],
    now: datetime,
) -> Role:
    lock_access(db)
    check_can_give(db, actor, permissions)
    check_name_is_free(db, name)
    role_id = uuid.uuid4()
    role = Role(
        id=role_id,
        key=f"custom-{role_id}",
        name=name,
        description=description,
        is_system=False,
        created_at=now,
    )
    db.add(role)
    db.flush()
    db.add_all(RolePermission(role_id=role_id, permission_key=key) for key in set(permissions))
    record(db, actor, "role.created", about(role), now, {"permissions": sorted(set(permissions))})
    db.commit()
    return role


def check_can_edit(db: Session, actor: User, role: Role) -> list[User]:
    """Returns the people who hold the role, whom any edit affects."""
    if role.is_system:
        raise refusal("Built-in roles can't be changed. Copy it to a new role instead.")
    if beyond := permissions_in(db, [role]) - permissions_of(db, actor.id):
        raise refusal(f"This role has a permission that you don't have: {describe(beyond)}.")
    holders = holders_of(db, role)
    if any(user.id == actor.id for user in holders):
        raise refusal("You hold this role, so another administrator has to change it.")
    return holders


@dataclass(frozen=True)
class Effect:
    """How many people an edit reaches, and how many of them gain or lose each permission."""

    people: int
    gained: dict[str, int]
    lost: dict[str, int]


def preview_edit(
    db: Session, actor: User, role_id: uuid.UUID, permissions: Collection[str]
) -> Effect:
    """Someone who has a permission through another role as well doesn't gain or lose it."""
    role = get_role(db, role_id)
    holders = check_can_edit(db, actor, role)
    check_can_give(db, actor, permissions)
    gained: Counter[str] = Counter()
    lost: Counter[str] = Counter()
    for user in holders:
        others = db.scalars(
            select(Role)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id, Role.id != role.id)
        )
        elsewhere = permissions_in(db, others)
        before, after = permissions_of(db, user.id), elsewhere | set(permissions)
        check_shared_account(user, after)
        gained.update(after - before)
        lost.update(before - after)
    return Effect(len(holders), dict(gained), dict(lost))


def edit_role(
    db: Session,
    actor: User,
    role_id: uuid.UUID,
    name: str,
    description: str,
    permissions: Collection[str],
    now: datetime,
) -> None:
    lock_access(db)
    preview_edit(db, actor, role_id, permissions)  # makes every check again
    role = get_role(db, role_id)
    check_name_is_free(db, name, role)
    before, after = permissions_in(db, [role]), set(permissions)
    details = {"added": sorted(after - before), "removed": sorted(before - after)}
    if role.name != name:
        details["name"] = {"from": role.name, "to": name}
    role.name, role.description = name, description
    db.execute(
        delete(RolePermission).where(
            RolePermission.role_id == role.id, RolePermission.permission_key.in_(before - after)
        )
    )
    db.add_all(RolePermission(role_id=role.id, permission_key=key) for key in after - before)
    record(db, actor, "role.updated", about(role), now, details)
    db.commit()


def delete_role(db: Session, actor: User, role_id: uuid.UUID, now: datetime) -> None:
    lock_access(db)
    role = get_role(db, role_id)
    if holders := check_can_edit(db, actor, role):
        count = len(holders)
        message = f"{count} {'person holds' if count == 1 else 'people hold'} this role."
        raise AppError(409, "role_in_use", f"{message} Give them another role first.")
    if has_open_request(db, role):
        message = "Someone has an open request for this role. Decide it first."
        raise AppError(409, "role_in_use", message)
    record(db, actor, "role.deleted", about(role), now)
    db.delete(role)
    db.commit()
