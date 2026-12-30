"""The organization profile and business units. Both are only text and labels."""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import record
from app.core.errors import AppError
from app.models import BusinessUnit, OrganizationProfile, Team, User
from app.org.schemas import ProfileForm, ProfileOut, UnitForm, UnitOut


def get_profile(db: Session) -> ProfileOut:
    profile = db.get(OrganizationProfile, 1)
    editor = db.get(User, profile.updated_by_user_id) if profile.updated_by_user_id else None
    names = [name for name in ProfileOut.model_fields if name != "updated_by"]
    return ProfileOut(
        **{name: getattr(profile, name) for name in names},
        updated_by=editor.display_name if editor else None,
    )


def save_profile(db: Session, actor: User, form: ProfileForm, now: datetime) -> None:
    profile = db.get(OrganizationProfile, 1, with_for_update=True)
    changed = [name for name, value in form if getattr(profile, name) != value]
    if not changed:
        return
    for name in changed:
        setattr(profile, name, getattr(form, name))
    profile.updated_at, profile.updated_by_user_id = now, actor.id
    target = ("organization", None, profile.display_name)
    record(db, actor, "organization.updated", target, now, {"changed": sorted(changed)})
    db.commit()


def list_units(db: Session) -> list[UnitOut]:
    def count(model):
        return (
            select(func.count()).where(model.business_unit_id == BusinessUnit.id).scalar_subquery()
        )

    names = [name for name in UnitOut.model_fields if name not in ("teams", "users")]
    return [
        UnitOut(**{name: getattr(unit, name) for name in names}, teams=teams, users=users)
        for unit, teams, users in db.execute(
            select(BusinessUnit, count(Team), count(User)).order_by(func.lower(BusinessUnit.name))
        )
    ]


def get_unit(db: Session, unit_id: uuid.UUID) -> BusinessUnit:
    unit = db.get(BusinessUnit, unit_id)
    if unit is None:
        raise AppError(404, "unit_not_found", "This business unit doesn't exist.")
    return unit


def save_unit(
    db: Session, actor: User, unit_id: uuid.UUID | None, form: UnitForm, now: datetime
) -> None:
    for column, label in ((BusinessUnit.name, "name"), (BusinessUnit.code, "code")):
        value = getattr(form, label)
        taken = value and db.scalar(select(BusinessUnit).where(func.lower(column) == value.lower()))
        if taken and taken.id != unit_id:
            raise AppError(409, f"{label}_taken", f"Another business unit has this {label}.")
    if unit_id is None:
        unit = BusinessUnit(id=uuid.uuid4(), created_at=now)
        db.add(unit)
    else:
        unit = get_unit(db, unit_id)
    changed = [name for name, value in form if getattr(unit, name) != value]
    for name, value in form:
        setattr(unit, name, value)
    db.flush()
    if changed:
        action = "unit.updated" if unit_id else "unit.created"
        target = ("business_unit", unit.id, unit.name)
        record(db, actor, action, target, now, {"is_active": unit.is_active})
    db.commit()
