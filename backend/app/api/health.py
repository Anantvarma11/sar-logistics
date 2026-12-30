"""Public health check. It says nothing about versions, addresses or data."""

from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import Db

router = APIRouter()


class Health(BaseModel):
    status: Literal["ok", "unavailable"]


@router.get("/health")
def health(db: Db, response: Response) -> Health:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        response.status_code = 503
        return Health(status="unavailable")
    return Health(status="ok")
