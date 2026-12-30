"""Settings: projects, and who can open their datasets."""

import uuid

from fastapi import APIRouter

from app.access.checks import Permissions, require_permission
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.org import projects
from app.org.schemas import AccessForm, ProjectForm, ProjectList

router = APIRouter(prefix="/projects")
manage = require_permission("projects.manage")


@router.get("", dependencies=[require_permission("access.view", "projects.manage")])
def all_projects(user: CurrentUser, held: Permissions, db: Db) -> ProjectList:
    return projects.list_projects(db, user, held)


@router.post("", status_code=201, dependencies=[manage])
def add_project(
    actor: CurrentUser, held: Permissions, db: Db, now: Now, form: ProjectForm
) -> ProjectList:
    projects.save_project(db, actor, None, form, now)
    return projects.list_projects(db, actor, held)


@router.put("/{project_id}", dependencies=[manage])
def edit_project(
    project_id: uuid.UUID,
    actor: CurrentUser,
    held: Permissions,
    db: Db,
    now: Now,
    form: ProjectForm,
) -> ProjectList:
    projects.save_project(db, actor, project_id, form, now)
    return projects.list_projects(db, actor, held)


@router.post("/{project_id}/access", dependencies=[manage])
def give_access(
    project_id: uuid.UUID,
    actor: CurrentUser,
    held: Permissions,
    db: Db,
    now: Now,
    form: AccessForm,
) -> ProjectList:
    projects.add_access(db, actor, project_id, form, now)
    return projects.list_projects(db, actor, held)


@router.delete("/{project_id}/access/{access_id}", dependencies=[manage])
def remove_access(
    project_id: uuid.UUID,
    access_id: uuid.UUID,
    actor: CurrentUser,
    held: Permissions,
    db: Db,
    now: Now,
) -> ProjectList:
    projects.remove_access(db, actor, project_id, access_id, now)
    return projects.list_projects(db, actor, held)


@router.put("/{project_id}/datasets/{batch_id}", dependencies=[manage])
def move_dataset(
    project_id: uuid.UUID,
    batch_id: uuid.UUID,
    actor: CurrentUser,
    held: Permissions,
    db: Db,
    now: Now,
) -> ProjectList:
    projects.move_dataset(db, actor, project_id, batch_id, now)
    return projects.list_projects(db, actor, held)
