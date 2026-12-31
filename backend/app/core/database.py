"""Database engine and one session per request."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.pool import NullPool

from app.core.settings import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> Engine:
    # The hosted database already pools connections, and serverless instances come and go. So the
    # app keeps no pool of its own, and doesn't use prepared statements, which a pooler can't share.
    # An error's text would list the values being saved, so those are hidden.
    return create_engine(
        url,
        poolclass=NullPool,
        connect_args={"prepare_threshold": None},
        hide_parameters=True,
    )


@lru_cache
def get_engine() -> Engine:
    return make_engine(get_settings().database_url)


def get_db() -> Iterator[Session]:
    # Services commit explicitly. Anything uncommitted is rolled back when the session closes.
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session


Db = Annotated[Session, Depends(get_db)]
