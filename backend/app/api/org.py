"""Settings: the organization profile, business units and teams."""

import uuid

from fastapi import APIRouter

from app.access.checks import Permissions, require_permission
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.org import service, teams
from app.org.schemas import (
    MemberForm,
    ProfileForm,
    ProfileOut,
    TeamDetail,
    TeamForm,
    TeamList,
    UnitForm,
    UnitOut,
)

router = APIRouter(prefix="/org")
view = require_permission("org.view")
manage = require_permission("org.manage")


@router.get("/profile", dependencies=[view])
def profile(db: Db) -> ProfileOut:
    return service.get_profile(db)


@router.put("/profile", dependencies=[manage])
def edit_profile(actor: CurrentUser, db: Db, now: Now, form: ProfileForm) -> ProfileOut:
    service.save_profile(db, actor, form, now)
    return service.get_profile(db)


@router.get("/units", dependencies=[view])
def units(db: Db) -> list[UnitOut]:
    return service.list_units(db)


@router.post("/units", status_code=201, dependencies=[manage])
def add_unit(actor: CurrentUser, db: Db, now: Now, form: UnitForm) -> list[UnitOut]:
    service.save_unit(db, actor, None, form, now)
    return service.list_units(db)


@router.put("/units/{unit_id}", dependencies=[manage])
def edit_unit(
    unit_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now, form: UnitForm
) -> list[UnitOut]:
    service.save_unit(db, actor, unit_id, form, now)
    return service.list_units(db)


@router.get("/teams", dependencies=[view])
def all_teams(held: Permissions, db: Db) -> TeamList:
    return teams.list_teams(db, held)


@router.post("/teams", status_code=201, dependencies=[manage])
def add_team(actor: CurrentUser, held: Permissions, db: Db, now: Now, form: TeamForm) -> TeamDetail:
    team_id = teams.save_team(db, actor, None, form, now)
    return teams.get_detail(db, actor, held, team_id)


@router.get("/teams/{team_id}", dependencies=[view])
def one_team(team_id: uuid.UUID, user: CurrentUser, held: Permissions, db: Db) -> TeamDetail:
    return teams.get_detail(db, user, held, team_id)


@router.put("/teams/{team_id}", dependencies=[manage])
def edit_team(
    team_id: uuid.UUID, actor: CurrentUser, held: Permissions, db: Db, now: Now, form: TeamForm
) -> TeamDetail:
    teams.save_team(db, actor, team_id, form, now)
    return teams.get_detail(db, actor, held, team_id)


# The service lets a team's owner do these two as well.
@router.post("/teams/{team_id}/members", dependencies=[view])
def add_member(
    team_id: uuid.UUID, actor: CurrentUser, held: Permissions, db: Db, now: Now, form: MemberForm
) -> TeamDetail:
    teams.add_member(db, actor, held, team_id, form.user_id, now)
    return teams.get_detail(db, actor, held, team_id)


@router.delete("/teams/{team_id}/members/{user_id}", dependencies=[view])
def remove_member(
    team_id: uuid.UUID, user_id: uuid.UUID, actor: CurrentUser, held: Permissions, db: Db, now: Now
) -> TeamDetail:
    teams.remove_member(db, actor, held, team_id, user_id, now)
    return teams.get_detail(db, actor, held, team_id)
