"""Fictional people and teams for trying the settings pages. Every name begins with "Sample"."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.audit import record
from app.auth.passwords import generate_password, hash_password
from app.core.errors import AppError
from app.models import (
    AccessRequest,
    BusinessUnit,
    Project,
    ProjectAccess,
    Role,
    Team,
    TeamMember,
    User,
    UserRole,
)
from app.org.projects import REVIEW_PROJECT_ID

PEOPLE = [("Sample Asha", "analyst"), ("Sample Bela", "salesperson"),
          ("Sample Chandra", "salesperson"), ("Sample Dev", "analyst")]  # fmt: skip
TARGET = ("organization", None, "Sample records")


def find_samples(db: Session, model) -> list[uuid.UUID]:
    return list(db.scalars(select(model.id).where(model.is_sample)))


def add_samples(db: Session, now: datetime) -> None:
    """Real creation times, and no invented decisions, sign-ins or activity."""
    if any(find_samples(db, model) for model in (User, Team, BusinessUnit)):
        raise AppError(409, "samples_exist", "The sample records are already there.")
    roles = dict(db.execute(select(Role.key, Role.id)).all())
    units = [
        BusinessUnit(id=uuid.uuid4(), name=f"Sample Unit {n}", is_sample=True, created_at=now)
        for n in ("One", "Two")
    ]
    db.add_all(units)
    db.flush()
    people = []
    for index, (name, role) in enumerate(PEOPLE):
        user = User(
            id=uuid.uuid4(),
            username=name.lower().replace(" ", "."),
            display_name=name,
            password_hash=hash_password(generate_password()),  # thrown away: nobody can sign in
            is_sample=True,
            business_unit_id=units[index % 2].id,
            created_at=now,
            password_changed_at=now,
        )
        people.append(user)
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role_id=roles[role], granted_at=now))
    for index, unit in enumerate(units):
        team = Team(
            id=uuid.uuid4(),
            name=f"Sample Team {('One', 'Two')[index]}",
            business_unit_id=unit.id,
            owner_user_id=people[index].id,
            is_sample=True,
            created_at=now,
        )
        db.add(team)
        db.flush()
        members = (people[index], people[index + 2])
        db.add_all(TeamMember(team_id=team.id, user_id=m.id, added_at=now) for m in members)
    project = db.get(Project, REVIEW_PROJECT_ID)
    for user, kind, target_id, target_name in (
        (people[1], "role", roles["analyst"], "Analyst"),
        (people[0], "project", project.id, project.name),
    ):
        db.add(
            AccessRequest(
                requester_user_id=user.id,
                kind=kind,
                role_id=target_id if kind == "role" else None,
                project_id=target_id if kind == "project" else None,
                target_name=target_name,
                reason="Sample request, to try out a decision.",
                created_at=now,
            )
        )
    record(db, None, "samples.added", TARGET, now)
    db.commit()


def remove_samples(db: Session, now: datetime) -> str:
    """Removes only sample rows. Something real that pointed at one is kept without the link."""
    people, teams, units = (find_samples(db, model) for model in (User, Team, BusinessUnit))
    if not (people or teams or units):
        return "There are no sample records."
    db.execute(delete(AccessRequest).where(AccessRequest.requester_user_id.in_(people)))
    for model in (TeamMember, ProjectAccess):
        db.execute(delete(model).where(or_(model.user_id.in_(people), model.team_id.in_(teams))))
    db.execute(delete(UserRole).where(UserRole.user_id.in_(people)))
    db.execute(update(Team).where(Team.owner_user_id.in_(people)).values(owner_user_id=None))
    db.execute(delete(Team).where(Team.id.in_(teams)))
    for model in (Team, User):
        link = model.business_unit_id
        db.execute(update(model).where(link.in_(units)).values(business_unit_id=None))
    db.execute(delete(User).where(User.id.in_(people)))
    db.execute(delete(BusinessUnit).where(BusinessUnit.id.in_(units)))
    record(db, None, "samples.removed", TARGET, now)
    db.commit()
    left = db.scalar(select(func.count()).select_from(User).where(User.is_sample))
    return f"Removed the sample records. {left} sample users are left."
