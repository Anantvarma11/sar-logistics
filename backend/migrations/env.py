"""Alembic setup. Uses the direct database address, never the pooled one."""

from alembic import context

import app.models  # noqa: F401  (registers the tables)
from app.core.database import Base, make_engine
from app.core.settings import get_settings


def run_migrations() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url_unpooled or settings.database_url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
