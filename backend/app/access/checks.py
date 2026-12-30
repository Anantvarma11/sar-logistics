"""What the signed-in user may do, read on every request so that a change applies at once."""

import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access.permissions import PERMISSIONS
from app.auth.dependencies import CurrentUser
from app.core.database import Db
from app.core.errors import AppError
from app.models import RolePermission, UserRole


def permissions_of(db: Session, user_id: uuid.UUID) -> frozenset[str]:
    """The permissions of all the user's roles together."""
    return frozenset(
        db.scalars(
            select(RolePermission.permission_key)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .where(UserRole.user_id == user_id)
        )
    )


def user_permissions(user: CurrentUser, db: Db) -> frozenset[str]:
    return permissions_of(db, user.id)


Permissions = Annotated[frozenset[str], Depends(user_permissions)]


class Access:
    """What a route declares. Every private route has exactly one, and a test checks that."""

    def __init__(self, *any_of: str, before_password_change: bool = False) -> None:
        if unknown := set(any_of) - set(PERMISSIONS):
            raise ValueError(f"Unknown permission: {unknown}")
        self.any_of = any_of  # empty when everyone signed in may use the route for themselves
        self.before_password_change = before_password_change

    def __call__(self, user: CurrentUser, held: Permissions) -> None:
        if user.must_change_password and not self.before_password_change:
            raise AppError(403, "password_change_required", "Choose a new password first.")
        if self.any_of and held.isdisjoint(self.any_of):
            wanted = PERMISSIONS[self.any_of[0]].label
            message = f"Your account doesn't have the permission this needs: {wanted}."
            raise AppError(403, "forbidden", message, {"permission": self.any_of[0]})


def require_permission(*any_of: str):
    return Depends(Access(*any_of))


# For what every signed-in person may do with their own account and records.
own_account = Depends(Access())
own_account_before_password_change = Depends(Access(before_password_change=True))
