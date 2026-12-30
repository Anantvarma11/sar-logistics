"""Accounts and their roles. Each function checks the rules, saves the change and records it."""

import uuid
from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.access.rules import (
    check_administrator_remains,
    check_can_control,
    check_can_give,
    check_not_self,
    check_shared_account,
    count_administrators,
    lock_access,
    refusal,
)
from app.audit import about_user, record
from app.auth.passwords import generate_password, hash_password
from app.auth.service import find_user, normalize_username
from app.auth.sessions import revoke_user_sessions
from app.core.errors import AppError
from app.models import BusinessUnit, Role, RolePermission, User, UserRole
from app.notices import tell_about_account


def get_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id, populate_existing=True)
    if user is None:
        raise AppError(404, "user_not_found", "This user doesn't exist.")
    return user


def roles_of(db: Session, user_id: uuid.UUID) -> list[Role]:
    held = select(UserRole.role_id).where(UserRole.user_id == user_id)
    return list(db.scalars(select(Role).where(Role.id.in_(held)).order_by(Role.name)))


def find_roles(db: Session, role_ids: Iterable[uuid.UUID]) -> list[Role]:
    wanted = set(role_ids)
    roles = list(db.scalars(select(Role).where(Role.id.in_(wanted)).order_by(Role.name)))
    if len(roles) != len(wanted):
        raise AppError(422, "unknown_role", "One of these roles doesn't exist any more.")
    return roles


def permissions_in(db: Session, roles: Iterable[Role]) -> set[str]:
    ids = [role.id for role in roles]
    return set(
        db.scalars(select(RolePermission.permission_key).where(RolePermission.role_id.in_(ids)))
    )


def change_roles(
    db: Session, actor: User | None, user: User, role_ids: Iterable[uuid.UUID], now: datetime
) -> None:
    """Replace the user's roles. The caller commits, so this can be part of a larger change."""
    lock_access(db)
    check_not_self(actor, user.id, "change your own roles")
    check_can_control(db, actor, user)
    before = {role.id: role for role in roles_of(db, user.id)}
    after = {role.id: role for role in find_roles(db, role_ids)}
    added = [role for role in after.values() if role.id not in before]
    removed = [role for role in before.values() if role.id not in after]
    if not added and not removed:
        return
    check_can_give(db, actor, permissions_in(db, added))
    check_shared_account(user, permissions_in(db, after.values()))
    administrators = count_administrators(db)
    db.execute(
        delete(UserRole).where(
            UserRole.user_id == user.id, UserRole.role_id.in_([role.id for role in removed])
        )
    )
    granted_by = actor.id if actor else None
    db.add_all(
        UserRole(user_id=user.id, role_id=role.id, granted_by_user_id=granted_by, granted_at=now)
        for role in added
    )
    check_administrator_remains(db, administrators)
    changes = {"added": [r.name for r in added], "removed": [r.name for r in removed]}
    record(db, actor, "user.roles_changed", about_user(user), now, changes)
    if user.created_at != now:  # a new account's first roles are no news to its owner
        words = [f"{word} {', '.join(names)}" for word, names in changes.items() if names]
        tell_about_account(db, user, f"Your roles changed: {'; '.join(words)}.", now, actor)


def set_roles(
    db: Session, actor: User, user_id: uuid.UUID, role_ids: Iterable[uuid.UUID], now: datetime
) -> None:
    change_roles(db, actor, get_user(db, user_id), role_ids, now)
    db.commit()


def add_user(
    db: Session,
    actor: User | None,
    username: str,
    display_name: str,
    role_ids: Iterable[uuid.UUID],
    now: datetime,
    *,
    job_title: str | None = None,
    password: str | None = None,
    is_shared: bool = False,
) -> tuple[User, str]:
    """Without a password, a temporary one is made. It is returned once and must be changed."""
    username = normalize_username(username)
    if not username or len(username) > 64 or not username.isprintable() or " " in username:
        raise AppError(422, "invalid_username", "Use 1 to 64 characters without spaces.")
    if find_user(db, username):
        raise AppError(409, "username_taken", "That username already exists.")
    chosen = password or generate_password()
    user = User(
        username=username,
        display_name=display_name,
        job_title=job_title,
        password_hash=hash_password(chosen),
        must_change_password=password is None,
        is_shared=is_shared,
        created_at=now,
        password_changed_at=now,
    )
    db.add(user)
    db.flush()
    record(db, actor, "user.created", about_user(user), now, {"username": username})
    change_roles(db, actor, user, role_ids, now)
    db.commit()
    return user, chosen


def edit_user(
    db: Session, actor: User, user_id: uuid.UUID, changes: dict[str, str | None], now: datetime
) -> None:
    lock_access(db)
    user = get_user(db, user_id)
    check_can_control(db, actor, user)
    unit_id = changes.get("business_unit_id")
    if unit_id and unit_id != user.business_unit_id:
        unit = db.get(BusinessUnit, unit_id)
        if unit is None or not unit.is_active:
            raise AppError(422, "unknown_unit", "Choose an active business unit.")
    save_details(db, actor, user, changes, now)
    db.commit()


def save_details(
    db: Session, actor: User, user: User, changes: dict[str, str | None], now: datetime
) -> None:
    """Names and titles are safe to keep in the history. An email address is not."""
    changed = {k: v for k, v in changes.items() if getattr(user, k) != v}
    if not changed:
        return
    details = {
        name: "changed"
        if name in ("contact_email", "business_unit_id")
        else {"from": getattr(user, name), "to": value}
        for name, value in changed.items()
    }
    for name, value in changed.items():
        setattr(user, name, value)
    record(db, actor, "user.updated", about_user(user), now, details)


def set_active(
    db: Session, actor: User, user_id: uuid.UUID, is_active: bool, now: datetime
) -> None:
    lock_access(db)
    user = get_user(db, user_id)
    check_not_self(actor, user.id, "deactivate or reactivate your own account")
    check_can_control(db, actor, user)
    if user.is_active == is_active:
        return
    administrators = count_administrators(db)
    user.is_active = is_active
    if not is_active:
        revoke_user_sessions(db, user, now)
    check_administrator_remains(db, administrators)
    action = "user.reactivated" if is_active else "user.deactivated"
    record(db, actor, action, about_user(user), now)
    word = "reactivated" if is_active else "deactivated"
    tell_about_account(db, user, f"Your account was {word}.", now, actor)
    db.commit()


def reset_password(db: Session, actor: User, user_id: uuid.UUID, now: datetime) -> str:
    """Returns the temporary password, which is stored only as a hash and can't be shown again."""
    lock_access(db)
    user = get_user(db, user_id)
    check_not_self(actor, user.id, "reset your own password here")
    check_can_control(db, actor, user)
    if user.is_sample:
        raise refusal("A sample user can never sign in, so it has no password to reset.")
    password = generate_password()
    user.password_hash = hash_password(password)
    user.password_changed_at = now
    # Nobody could change it in the app, so a shared account keeps the password it is given.
    user.must_change_password = not user.is_shared
    revoke_user_sessions(db, user, now)
    record(db, actor, "user.password_reset", about_user(user), now)
    tell_about_account(db, user, "An administrator reset your password.", now, actor)
    db.commit()
    return password


def sign_out_everywhere(db: Session, actor: User, user_id: uuid.UUID, now: datetime) -> int:
    lock_access(db)
    user = get_user(db, user_id)
    check_not_self(actor, user.id, "do this to your own account here")
    check_can_control(db, actor, user)
    ended = revoke_user_sessions(db, user, now)
    record(db, actor, "user.signed_out_everywhere", about_user(user), now, {"sessions": ended})
    tell_about_account(db, user, "An administrator signed you out everywhere.", now, actor)
    db.commit()
    return ended


def set_shared(db: Session, user: User, is_shared: bool, now: datetime) -> None:
    """Only from the command line."""
    lock_access(db)
    administrators = count_administrators(db)
    user.is_shared = is_shared
    if is_shared:
        check_shared_account(user, permissions_in(db, roles_of(db, user.id)))
        user.must_change_password = False
    check_administrator_remains(db, administrators)
    record(db, None, "user.updated", about_user(user), now, {"is_shared": is_shared})
    db.commit()
