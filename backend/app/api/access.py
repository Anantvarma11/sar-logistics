"""Settings: users, and roles with their permissions."""

import uuid

from fastapi import APIRouter

from app.access import roles, users, views
from app.access.checks import Permissions, require_permission
from app.access.schemas import (
    EffectOut,
    NewUser,
    PermissionChoice,
    RoleChoice,
    RoleInput,
    RoleList,
    SessionsEnded,
    TemporaryPassword,
    UserChanges,
    UserDetail,
    UserList,
)
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db

router = APIRouter(prefix="/access")
view = require_permission("access.view")
manage_users = require_permission("users.manage")
manage_roles = require_permission("roles.manage")


@router.get("/users", dependencies=[view])
def all_users(db: Db) -> UserList:
    return views.list_users(db)


@router.post("/users", status_code=201, dependencies=[manage_users])
def add_user(actor: CurrentUser, db: Db, now: Now, form: NewUser) -> TemporaryPassword:
    user, password = users.add_user(
        db, actor, form.username, form.display_name, form.role_ids, now, job_title=form.job_title
    )
    return TemporaryPassword(
        user_id=user.id, username=user.username, password=password, must_change=True
    )


@router.get("/users/{user_id}", dependencies=[view])
def one_user(
    user_id: uuid.UUID, viewer: CurrentUser, held: Permissions, db: Db, now: Now
) -> UserDetail:
    return views.user_detail(db, viewer, held, user_id, now)


@router.patch("/users/{user_id}", dependencies=[manage_users])
def edit_user(
    user_id: uuid.UUID, actor: CurrentUser, held: Permissions, db: Db, now: Now, form: UserChanges
) -> UserDetail:
    users.edit_user(db, actor, user_id, form.model_dump(exclude_unset=True), now)
    return views.user_detail(db, actor, held, user_id, now)


@router.put("/users/{user_id}/roles", dependencies=[manage_users])
def set_roles(
    user_id: uuid.UUID, actor: CurrentUser, held: Permissions, db: Db, now: Now, form: RoleChoice
) -> UserDetail:
    users.set_roles(db, actor, user_id, form.role_ids, now)
    return views.user_detail(db, actor, held, user_id, now)


@router.post("/users/{user_id}/password", dependencies=[manage_users])
def reset_password(user_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now) -> TemporaryPassword:
    password = users.reset_password(db, actor, user_id, now)
    user = users.get_user(db, user_id)
    return TemporaryPassword(
        user_id=user.id,
        username=user.username,
        password=password,
        must_change=user.must_change_password,
    )


@router.post("/users/{user_id}/sign-out", dependencies=[manage_users])
def sign_out_everywhere(user_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now) -> SessionsEnded:
    return SessionsEnded(ended=users.sign_out_everywhere(db, actor, user_id, now))


@router.post("/users/{user_id}/deactivate", status_code=204, dependencies=[manage_users])
def deactivate(user_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now) -> None:
    users.set_active(db, actor, user_id, False, now)


@router.post("/users/{user_id}/reactivate", status_code=204, dependencies=[manage_users])
def reactivate(user_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now) -> None:
    users.set_active(db, actor, user_id, True, now)


@router.get("/roles", dependencies=[view])
def all_roles(db: Db) -> RoleList:
    return views.list_roles(db)


@router.post("/roles", status_code=201, dependencies=[manage_roles])
def add_role(actor: CurrentUser, db: Db, now: Now, form: RoleInput) -> RoleList:
    roles.add_role(db, actor, form.name, form.description, form.permissions, now)
    return views.list_roles(db)


@router.post("/roles/{role_id}/preview", dependencies=[manage_roles])
def preview_role(
    role_id: uuid.UUID, actor: CurrentUser, db: Db, form: PermissionChoice
) -> EffectOut:
    """What saving would change, without saving it."""
    return EffectOut(**vars(roles.preview_edit(db, actor, role_id, form.permissions)))


@router.put("/roles/{role_id}", dependencies=[manage_roles])
def edit_role(
    role_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now, form: RoleInput
) -> RoleList:
    roles.edit_role(db, actor, role_id, form.name, form.description, form.permissions, now)
    return views.list_roles(db)


@router.delete("/roles/{role_id}", dependencies=[manage_roles])
def delete_role(role_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now) -> RoleList:
    roles.delete_role(db, actor, role_id, now)
    return views.list_roles(db)
