"""Settings: company sign-in, session limits, the SSO draft and the audit history."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.access.checks import require_permission
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.security import service
from app.security.schemas import (
    DraftForm,
    HistoryPage,
    LimitsForm,
    SecuritySettings,
    SignInFacts,
)

router = APIRouter(prefix="/security")
view = require_permission("access.view")
manage = require_permission("security.manage")


@router.get("/sign-in", dependencies=[view])
def sign_in_facts(db: Db, now: Now) -> SignInFacts:
    return service.sign_in_facts(db, now)


@router.get("/settings", dependencies=[require_permission("access.view", "security.manage")])
def settings(db: Db) -> SecuritySettings:
    return service.get_settings(db)


@router.put("/limits", dependencies=[manage])
def change_limits(actor: CurrentUser, db: Db, now: Now, form: LimitsForm) -> SecuritySettings:
    service.save_limits(db, actor, form, now)
    return service.get_settings(db)


@router.put("/sso-draft", dependencies=[manage])
def change_draft(actor: CurrentUser, db: Db, now: Now, form: DraftForm) -> SecuritySettings:
    service.save_draft(db, actor, form, now)
    return service.get_settings(db)


@router.get("/history", dependencies=[view])
def history(
    db: Db,
    person: uuid.UUID | None = None,
    action: Annotated[str | None, Query(max_length=100)] = None,
    first_day: date | None = None,
    last_day: Annotated[date | None, Query(lt=date.max)] = None,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
) -> HistoryPage:
    return service.get_history(db, person, action, first_day, last_day, page)
