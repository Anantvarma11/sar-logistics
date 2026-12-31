"""Alembic setup. Uses the direct database address, never the pooled one."""

from alembic import context
from alembic.util import CommandError

import app.models  # noqa: F401  (registers the tables)
from app.core.database import Base, make_engine
from app.core.errors import describe_failure
from app.core.settings import Settings, get_settings


def run_migrations(settings: Settings) -> None:
    engine = make_engine(settings.database_url_unpooled or settings.database_url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


settings = get_settings()
try:
    run_migrations(settings)
except CommandError:
    raise
except Exception as exc:
    # Without "from None", Python would also print the first error, which can quote rows.
    described = ", ".join(f"{name} {value}" for name, value in describe_failure(exc).items())
    raise CommandError(f"The migration failed and was undone: {described}") from None
