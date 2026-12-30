"""Home: one answer with a section for each part of the page."""

from fastapi import APIRouter

from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db
from app.home import Home, build_home

router = APIRouter()


@router.get("/home")
def home(user: CurrentUser, db: Db, now: Now) -> Home:
    return build_home(db, user, now)
