"""Projects: named groups of datasets, and who can open them.

can_open() is the one rule for every shared dataset. app/reporting/batches.py uses it for every
query, so no page or download can forget it.
"""

import uuid
from collections import defaultdict
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.access.rules import lock_access
from app.audit import record
from app.core.errors import AppError
from app.models import (
    Project,
    ProjectAccess,
    Team,
    TeamMember,
    UploadBatch,
    User,
)
from app.org.schemas import (
    AccessForm,
    AccessOut,
    DatasetOut,
    NamedId,
    PersonOut,
    ProjectForm,
    ProjectList,
    ProjectOut,
)

# Made by a migration. The command line attaches the shared SAR dataset to it, whatever its name.
REVIEW_PROJECT_ID = uuid.UUID("5a8f6b1e-3c1d-4c52-9d5e-0f3b7a2c9e10")


def active_teams_of(user_id: uuid.UUID):
    return (
        select(TeamMember.team_id)
        .join(Team, Team.id == TeamMember.team_id)
        .where(TeamMember.user_id == user_id, Team.is_active)
    )


def openable_projects(user_id: uuid.UUID):
    """Active projects that the user can open directly or through an active team."""
    return (
        select(ProjectAccess.project_id)
        .join(Project, Project.id == ProjectAccess.project_id)
        .where(
            Project.is_active,
            or_(
                ProjectAccess.user_id == user_id,
                ProjectAccess.team_id.in_(active_teams_of(user_id)),
            ),
        )
    )


def can_open(db: Session, user_id: uuid.UUID, project_id: uuid.UUID) -> bool:
    return project_id in set(db.scalars(openable_projects(user_id)))


def openable_names(db: Session, user_id: uuid.UUID) -> list[str]:
    query = select(Project.name).where(Project.id.in_(openable_projects(user_id)))
    return list(db.scalars(query.order_by(Project.name)))


def get_project(db: Session, project_id: uuid.UUID) -> Project:
    project = db.get(Project, project_id, populate_existing=True)
    if project is None:
        raise AppError(404, "project_not_found", "This project doesn't exist.")
    return project


def about(project: Project) -> tuple[str, uuid.UUID, str]:
    return ("project", project.id, project.name)


def person(user: User) -> PersonOut:
    names = ("id", "display_name", "username", "is_active", "is_sample")
    return PersonOut(**{name: getattr(user, name) for name in names})


def list_projects(db: Session, user: User, held: Collection[str]) -> ProjectList:
    mine = set(db.scalars(openable_projects(user.id)))
    datasets: dict[uuid.UUID, list[UploadBatch]] = defaultdict(list)
    for batch in db.scalars(
        select(UploadBatch)
        .where(UploadBatch.project_id.is_not(None), UploadBatch.status == "completed")
        .order_by(UploadBatch.created_at.desc())
    ):
        datasets[batch.project_id].append(batch)
    access: dict[uuid.UUID, list[AccessOut]] = defaultdict(list)
    for row, found in db.execute(
        select(ProjectAccess, User)
        .join(User, User.id == ProjectAccess.user_id)
        .order_by(func.lower(User.display_name), User.username)
    ):
        access[row.project_id].append(
            AccessOut(
                id=row.id, kind="user", name=found.display_name, detail=found.username,
                is_active=found.is_active, granted_at=row.granted_at,
            )
        )  # fmt: skip
    members = select(func.count()).where(TeamMember.team_id == Team.id).scalar_subquery()
    for row, team, count in db.execute(
        select(ProjectAccess, Team, members)
        .join(Team, Team.id == ProjectAccess.team_id)
        .order_by(func.lower(Team.name))
    ):
        access[row.project_id].append(
            AccessOut(
                id=row.id, kind="team", name=team.name,
                detail=f"{count} member{'' if count == 1 else 's'}",
                is_active=team.is_active, granted_at=row.granted_at,
            )
        )  # fmt: skip
    projects = [
        ProjectOut(
            id=project.id,
            name=project.name,
            description=project.description,
            is_active=project.is_active,
            can_open=project.id in mine,
            dataset_count=len(datasets[project.id]),
            datasets=[
                DatasetOut(id=b.id, file_name=b.file_name, created_at=b.created_at)
                for b in (datasets[project.id] if project.id in mine else [])
            ],
            access=access[project.id],
        )
        for project in db.scalars(select(Project).order_by(Project.created_at))
    ]
    if "projects.manage" not in held:
        return ProjectList(projects=projects, users=[], teams=[])
    users = select(User).where(User.is_active).order_by(func.lower(User.display_name))
    teams = select(Team).where(Team.is_active).order_by(func.lower(Team.name))
    return ProjectList(
        projects=projects,
        users=[person(user) for user in db.scalars(users)],
        teams=[NamedId(id=team.id, name=team.name) for team in db.scalars(teams)],
    )


def check_name(db: Session, name: str, project_id: uuid.UUID | None = None) -> None:
    taken = db.scalar(select(Project).where(func.lower(Project.name) == name.lower()))
    if taken and taken.id != project_id:
        raise AppError(409, "name_taken", "Another project already has this name.")


def save_project(
    db: Session, actor: User, project_id: uuid.UUID | None, form: ProjectForm, now: datetime
) -> None:
    lock_access(db)
    check_name(db, form.name, project_id)
    if project_id is None:
        project = Project(id=uuid.uuid4(), created_at=now)
        db.add(project)
    else:
        project = get_project(db, project_id)
    changed = [name for name, value in form if getattr(project, name) != value]
    for name, value in form:
        setattr(project, name, value)
    db.flush()
    action = "project.updated" if project_id else "project.created"
    if changed:
        record(db, actor, action, about(project), now, {"is_active": project.is_active})
    db.commit()


def give_access(
    db: Session, actor: User | None, project: Project, target: User | Team, now: datetime
) -> None:
    """The caller commits, so an approved request can include this."""
    is_user = isinstance(target, User)
    column = ProjectAccess.user_id if is_user else ProjectAccess.team_id
    held = select(ProjectAccess).where(ProjectAccess.project_id == project.id, column == target.id)
    if db.scalar(held):
        return
    db.add(
        ProjectAccess(
            project_id=project.id,
            user_id=target.id if is_user else None,
            team_id=None if is_user else target.id,
            granted_by_user_id=actor.id if actor else None,
            granted_at=now,
        )
    )
    details = {"to": target.display_name if is_user else target.name}
    record(db, actor, "project.access_given", about(project), now, details)


def add_access(
    db: Session, actor: User, project_id: uuid.UUID, form: AccessForm, now: datetime
) -> None:
    lock_access(db)
    project = get_project(db, project_id)
    model, target_id = (User, form.user_id) if form.user_id else (Team, form.team_id)
    target = db.get(model, target_id)
    if target is None or not target.is_active:
        raise AppError(422, "unknown_target", "Choose an active user or team.")
    give_access(db, actor, project, target, now)
    db.commit()


def remove_access(
    db: Session, actor: User, project_id: uuid.UUID, access_id: uuid.UUID, now: datetime
) -> None:
    lock_access(db)
    project = get_project(db, project_id)
    access = db.get(ProjectAccess, access_id)
    if access is None or access.project_id != project.id:
        raise AppError(404, "access_not_found", "This access was already removed.")
    take_access(db, actor, project, access, now)
    db.commit()


def take_access(
    db: Session, actor: User, project: Project, access: ProjectAccess, now: datetime
) -> None:
    """The caller commits, so an access review can include this."""
    if access.user_id:
        name = db.get(User, access.user_id).display_name
    else:
        name = db.get(Team, access.team_id).name
    db.delete(access)
    record(db, actor, "project.access_removed", about(project), now, {"from": name})


def move_dataset(
    db: Session, actor: User, project_id: uuid.UUID, batch_id: uuid.UUID, now: datetime
) -> None:
    """Only a shared dataset that the user can open now. Personal uploads never join a project."""
    lock_access(db)
    project = get_project(db, project_id)
    batch = db.scalar(
        select(UploadBatch).where(
            UploadBatch.id == batch_id,
            UploadBatch.owner_user_id.is_(None),
            UploadBatch.project_id.in_(openable_projects(actor.id)),
        )
    )
    if batch is None:
        raise AppError(404, "batch_not_found", "This dataset doesn't exist.")
    if batch.project_id != project.id:
        batch.project_id = project.id
        record(db, actor, "project.dataset_moved", about(project), now)
    db.commit()
