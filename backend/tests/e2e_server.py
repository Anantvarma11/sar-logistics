"""Starts the API for browser tests on its own new database, with throwaway accounts.

"name" to "name-9" are shared reviewer accounts, like the one SAR uses. There are several because
tests that save something would disturb each other. "name-administrator", "name-salesperson" and so
on belong to one person each.

The shared dataset is the fictional workbook, or the file named in E2E_SHARED_FILE.

Run by frontend/playwright.config.ts, which passes the account in environment variables.
"""

import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

BACKEND = Path(__file__).parents[1]
DATABASE = "sar_e2e"
FIXTURE = BACKEND.parent / "data/fixtures/workbook_fixture.xlsx"


def main() -> None:
    test_url = os.environ.get("TEST_DATABASE_URL") or dotenv_values(BACKEND / ".env").get(
        "TEST_DATABASE_URL"
    )
    if not test_url:
        raise SystemExit("Set TEST_DATABASE_URL before running the browser tests.")
    url = make_url(test_url).set(database=DATABASE).render_as_string(hide_password=False)
    os.environ.update(DATABASE_URL=url, DATABASE_URL_UNPOOLED=url, APP_ENV="test")

    from app.access.permissions import BUILT_IN_ROLES
    from app.access.users import add_user
    from app.cli import get_role
    from app.core.clock import utc_now
    from app.core.database import get_engine, make_engine
    from app.core.settings import to_psycopg_url
    from app.main import app
    from app.org.projects import REVIEW_PROJECT_ID, get_project, give_access
    from app.pipeline import ImportRequest, import_file

    shared = Path(os.environ.get("E2E_SHARED_FILE") or FIXTURE)
    with make_engine(to_psycopg_url(test_url)).connect() as connection:
        connection = connection.execution_options(isolation_level="AUTOCOMMIT")
        connection.execute(text(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {DATABASE}"))
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")

    with Session(get_engine()) as db:
        name, password = os.environ["E2E_USERNAME"], os.environ["E2E_PASSWORD"]
        shared_accounts = [name, *(f"{name}-{number}" for number in range(2, 10))]
        accounts = [(username, "reviewer", True) for username in shared_accounts]
        accounts += [(f"{name}-{role}", role, False) for role in BUILT_IN_ROLES]
        for username, role, is_shared in accounts:
            display_name = "Test Reviewer" if is_shared else f"Test {role.title()}"
            user, _ = add_user(
                db, None, username, display_name, [get_role(db, role).id], utc_now(),
                password=password, is_shared=is_shared,
            )  # fmt: skip
            give_access(db, None, get_project(db, REVIEW_PROJECT_ID), user, utc_now())
        import_file(db, ImportRequest(shared.read_bytes(), shared.name, None), utc_now())
    uvicorn.run(app, host="127.0.0.1", port=8001, access_log=False)


if __name__ == "__main__":
    main()
