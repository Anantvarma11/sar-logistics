"""Teams and their members. Joining a team can also open its projects."""

import uuid
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.access.permissions import PERMISSIONS
from app.access.rules import check_not_self, lock_access, refusal
from app.audit import record
from app.core.errors import AppError
from app.models import BusinessUnit, Project, ProjectAccess, Team, TeamMember, User
from app.org.projects import openable_names, person
from app.org.schemas import Candidate, NamedId, TeamDetail, TeamForm, TeamList, TeamOut

MANAGE = "org.manage"


def get_team(db: Session, team_id: uuid.UUID) -> Team:
    team = db.get(Team, team_id, populate_existing=True)
    if team is None:
        raise AppError(404, "team_not_found", "This team doesn't exist.")
    return team


def about(team: Team) -> tuple[str, uuid.UUID, str]:
    return ("team", team.id, team.name)


def as_out(team: Team, unit: BusinessUnit | None, owner: User | None, members: int) -> TeamOut:
    return TeamOut(
        id=team.id,
        name=team.name,
        description=team.description,
        is_active=team.is_active,
        is_sample=team.is_sample,
        unit=NamedId(id=unit.id, name=unit.name) if unit else None,
        owner=person(owner) if owner else None,
        members=members,
    )


def query_teams():
    members = select(func.count()).where(TeamMember.team_id == Team.id).scalar_subquery()
    return (
        select(Team, BusinessUnit, User, members)
        .outerjoin(BusinessUnit, BusinessUnit.id == Team.business_unit_id)
        .outerjoin(User, User.id == Team.owner_user_id)
    )


def active_people(db: Session) -> list[User]:
    query = select(User).where(User.is_active)
    return list(db.scalars(query.order_by(func.lower(User.display_name), User.username)))


def list_teams(db: Session, held: Collection[str]) -> TeamList:
    owners = active_people(db) if MANAGE in held else []
    return TeamList(
        teams=[as_out(*row) for row in db.execute(query_teams().order_by(func.lower(Team.name)))],
        owners=[person(user) for user in owners],
    )


def projects_of(db: Session, team: Team) -> list[str]:
    """Active projects that the team's members can open through it."""
    if not team.is_active:
        return []
    query = (
        select(Project.name)
        .join(ProjectAccess, ProjectAccess.project_id == Project.id)
        .where(ProjectAccess.team_id == team.id, Project.is_active)
    )
    return list(db.scalars(query.order_by(Project.name)))


def get_detail(db: Session, user: User, held: Collection[str], team_id: uuid.UUID) -> TeamDetail:
    get_team(db, team_id)
    row = db.execute(query_teams().where(Team.id == team_id)).one()
    team: Team = row[0]
    people = list(
        db.scalars(
            select(User)
            .join(TeamMember, TeamMember.user_id == User.id)
            .where(TeamMember.team_id == team_id)
            .order_by(func.lower(User.display_name), User.username)
        )
    )
    projects = projects_of(db, team)
    is_owner = team.owner_user_id == user.id
    can_change = MANAGE in held or is_owner
    candidates = []
    if can_change and team.is_active:
        members = {member.id for member in people}
        for found in active_people(db):
            if found.id in members or (MANAGE not in held and found.id == user.id):
                continue
            already = set(openable_names(db, found.id)) if projects else set()
            gains = [name for name in projects if name not in already]
            candidates.append(Candidate(**vars(person(found)), gains=gains))
    return TeamDetail(
        **vars(as_out(*row)),
        people=[person(member) for member in people],
        projects=projects,
        can_change_members=can_change,
        is_own_team=is_owner,
        candidates=candidates,
    )


def save_team(
    db: Session, actor: User, team_id: uuid.UUID | None, form: TeamForm, now: datetime
) -> uuid.UUID:
    lock_access(db)
    taken = db.scalar(select(Team).where(func.lower(Team.name) == form.name.lower()))
    if taken and taken.id != team_id:
        raise AppError(409, "name_taken", "Another team already has this name.")
    if team_id is None:
        team = Team(id=uuid.uuid4(), created_at=now)
    else:
        team = get_team(db, team_id)
    # What the team already has may stay, even if it was deactivated since.
    if form.business_unit_id and form.business_unit_id != team.business_unit_id:
        unit = db.get(BusinessUnit, form.business_unit_id)
        if unit is None or not unit.is_active:
            raise AppError(422, "unknown_unit", "Choose an active business unit.")
    if form.owner_user_id and form.owner_user_id != team.owner_user_id:
        owner = db.get(User, form.owner_user_id)
        if owner is None or not owner.is_active:
            raise AppError(422, "unknown_owner", "Choose an active user as the owner.")
    changed = [name for name, value in form if getattr(team, name) != value]
    for name, value in form:
        setattr(team, name, value)
    db.add(team)
    db.flush()
    if changed:
        action = "team.updated" if team_id else "team.created"
        record(db, actor, action, about(team), now, {"is_active": team.is_active})
    db.commit()
    return team.id


def check_can_change_members(
    db: Session, actor: User, held: Collection[str], team: Team, user_id: uuid.UUID
) -> None:
    if MANAGE in held:
        return
    if team.owner_user_id != actor.id:
        message = (
            f"Your account doesn't have the permission this needs: {PERMISSIONS[MANAGE].label}."
        )
        raise AppError(403, "forbidden", message, {"permission": MANAGE})
    check_not_self(actor, user_id, "add or remove yourself")


def add_member(
    db: Session,
    actor: User,
    held: Collection[str],
    team_id: uuid.UUID,
    user_id: uuid.UUID,
    now: datetime,
) -> None:
    lock_access(db)
    team = get_team(db, team_id)
    check_can_change_members(db, actor, held, team, user_id)
    if not team.is_active:
        raise AppError(409, "team_inactive", "This team is deactivated.")
    if MANAGE not in held:
        beyond = set(projects_of(db, team)) - set(openable_names(db, actor.id))
        if beyond:
            names = ", ".join(sorted(beyond))
            raise refusal(f"This team opens a project that you can't open yourself: {names}.")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppError(422, "unknown_user", "Choose an active user.")
    if db.get(TeamMember, (team.id, user.id)) is None:
        db.add(TeamMember(team_id=team.id, user_id=user.id, added_at=now))
        record(db, actor, "team.member_added", about(team), now, {"member": user.display_name})
    db.commit()


def remove_member(
    db: Session,
    actor: User,
    held: Collection[str],
    team_id: uuid.UUID,
    user_id: uuid.UUID,
    now: datetime,
) -> None:
    lock_access(db)
    team = get_team(db, team_id)
    check_can_change_members(db, actor, held, team, user_id)
    where = TeamMember.team_id == team.id, TeamMember.user_id == user_id
    if db.execute(delete(TeamMember).where(*where)).rowcount:
        name = db.get(User, user_id).display_name
        record(db, actor, "team.member_removed", about(team), now, {"member": name})
    db.commit()
