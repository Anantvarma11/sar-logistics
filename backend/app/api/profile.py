"""My Profile. Every route works only on the signed-in user's own account."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.access import profile
from app.access.checks import own_account
from app.access.schemas import ActivityPage, Profile, SessionsEnded, UserChanges
from app.auth.dependencies import CurrentSession, CurrentUser
from app.core.clock import Now
from app.core.database import Db

router = APIRouter(prefix="/profile", dependencies=[own_account])


@router.get("")
def my_profile(session: CurrentSession, db: Db, now: Now) -> Profile:
    return profile.get_profile(db, session, now)


@router.patch("")
def edit_my_profile(session: CurrentSession, db: Db, now: Now, form: UserChanges) -> Profile:
    profile.edit_profile(db, session.user, form.model_dump(exclude_unset=True), now)
    return profile.get_profile(db, session, now)


@router.post("/sign-out-others")
def sign_out_others(session: CurrentSession, db: Db, now: Now) -> SessionsEnded:
    return SessionsEnded(ended=profile.end_other_sessions(db, session, now))


@router.get("/activity")
def my_activity(
    user: CurrentUser, db: Db, page: Annotated[int, Query(ge=1, le=10_000)] = 1
) -> ActivityPage:
    return profile.get_activity(db, user, page)
