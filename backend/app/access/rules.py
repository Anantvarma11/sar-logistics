"""The rules against gaining extra access. Every change to a user or a role goes through these.

`actor` is None for the command line, where whoever can run it already controls the database. The
rules about shared accounts and the last administrator still apply there.
"""

import uuid
from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.access.checks import permissions_of
from app.access.permissions import ADMINISTRATOR, PERMISSIONS, is_administrative
from app.core.errors import AppError
from app.models import Role, User, UserRole


def refusal(message: str) -> AppError:
    return AppError(403, "access_rule", message)


def lock_access(db: Session) -> None:
    """Changes to access take turns until each one commits.

    Without this, two people could each remove the other administrator at the same moment, and both
    checks would still see one left.
    """
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended("access", 0))))


def check_not_self(actor: User | None, user_id: uuid.UUID, action: str) -> None:
    if actor and actor.id == user_id:
        raise refusal(f"You can't {action}. Ask another administrator.")


def check_can_give(db: Session, actor: User | None, permissions: Iterable[str]) -> None:
    """Nobody can hand out a permission they don't have."""
    if actor is None:
        return
    if beyond := set(permissions) - permissions_of(db, actor.id):
        raise refusal(f"You can't give a permission you don't have: {describe(beyond)}.")


def check_can_control(db: Session, actor: User | None, user: User) -> None:
    """Nobody can change the account of someone who is allowed to do more than they are."""
    if actor is None or actor.id == user.id:
        return
    if beyond := permissions_of(db, user.id) - permissions_of(db, actor.id):
        raise refusal(f"This person has a permission that you don't have: {describe(beyond)}.")


def check_shared_account(user: User, permissions: Iterable[str]) -> None:
    """One person using a shared account must not be able to lock the others out."""
    if user.is_shared and (found := {p for p in permissions if is_administrative(p)}):
        raise refusal(f"A shared account can't have this permission: {describe(found)}.")


def count_administrators(db: Session) -> int:
    """Only people who can really sign in and take responsibility are counted."""
    return db.scalar(
        select(func.count())
        .select_from(UserRole)
        .join(Role, Role.id == UserRole.role_id)
        .join(User, User.id == UserRole.user_id)
        .where(Role.key == ADMINISTRATOR, User.is_active, ~User.is_sample, ~User.is_shared)
    )


def check_administrator_remains(db: Session, before: int) -> None:
    db.flush()
    if before and not count_administrators(db):
        raise refusal("At least one active Administrator must remain.")


def describe(permissions: Iterable[str]) -> str:
    return "; ".join(PERMISSIONS[key].label for key in PERMISSIONS if key in set(permissions))
