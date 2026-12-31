"""A database failure never prints row values, query parameters, addresses or passwords.

Real processes are used, because the screen and the server's log are what has to stay clean. The
data is made up for each run. A failed test names the kind of value it found, not the value.
"""

import csv
import io
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, make_url, select, text
from sqlalchemy.orm import Session

from app import cli
from app.core.database import make_engine
from app.core.settings import to_psycopg_url
from app.ingestion.mapping import suggest_mapping
from app.models import Shipment, UploadBatch
from tests.conftest import BACKEND

ORIGIN = "http://testserver"
IMPORT = ["-m", "app.cli", "import-file"]
MIGRATE = ["-m", "alembic", "upgrade", "head"]

# What the database does when the 50th job is saved.
FAILURES = {
    "the message quotes the row": "raise exception 'bad row %', new using detail = new, hint = new",
    "a broken rule quotes the row": "new.row_status := null",
    "the connection is cut": "perform pg_terminate_backend(pg_backend_pid())",
}


@pytest.fixture
def secret() -> dict[str, str]:
    kinds = ("customer", "salesperson", "job number", "password")
    return {kind: f"Synthetic{secrets.token_hex(8)}" for kind in kinds}


@pytest.fixture
def file(secret: dict[str, str], tmp_path: Path) -> Path:
    columns = ("job_no,booking_date,zone,salesperson,customer,origin,destination,revenue,cost,"
               "currency").split(",")  # fmt: skip
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    for n in range(100):
        writer.writerow([f"{secret['job number']}-{n}", "2026-01-15", "North",
                         secret["salesperson"], secret["customer"], "INNSA", "AEJEA",
                         "1000", "900", "INR"])  # fmt: skip
    path = tmp_path / "synthetic.csv"
    path.write_text(out.getvalue())
    return path


@pytest.fixture(params=FAILURES.values(), ids=FAILURES.keys())
def failing(db: Session, request: pytest.FixtureRequest) -> Iterator[None]:
    db.execute(text("create sequence fail_at"))
    db.execute(
        text(
            "create function fail() returns trigger language plpgsql as $$ begin"
            f" if nextval('fail_at') = 50 then {request.param}; end if; return new; end $$"
        )
    )
    db.execute(
        text("create trigger fail before insert on shipments for each row execute function fail()")
    )
    db.commit()
    yield
    db.rollback()
    remove = "drop trigger fail on shipments; drop function fail(); drop sequence fail_at"
    db.execute(text(remove))
    db.commit()


def environment(address: str | None = None) -> dict[str, str]:
    address = address or os.environ["TEST_DATABASE_URL"]
    named = {"DATABASE_URL": address, "DATABASE_URL_UNPOOLED": address, "APP_ENV": "test"}
    return {**os.environ, **named, "APP_ORIGIN": ORIGIN}


def run(arguments: list, address: str | None = None) -> tuple[int, str]:
    done = subprocess.run(
        [sys.executable, *arguments],
        cwd=BACKEND, env=environment(address), capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    return done.returncode, done.stdout + done.stderr


def found(output: str, secret: dict[str, str]) -> list[str]:
    """Which kinds of private value are in the output."""
    url = make_url(os.environ["TEST_DATABASE_URL"])
    private = secret | {"address": f"{url.host}:{url.port}", "database password": url.password}
    kinds = [kind for kind, value in private.items() if value and value in output]
    return kinds + [sign for sign in ("Traceback", "[parameters:", "[SQL:") if sign in output]


def saved(db: Session) -> tuple[list[str], int]:
    db.rollback()
    statuses = list(db.scalars(select(UploadBatch.status).order_by(UploadBatch.status)))
    return statuses, db.scalar(select(func.count()).select_from(Shipment))


def test_an_import_that_fails(failing: None, db: Session, file: Path, secret: dict) -> None:
    code, output = run([*IMPORT, str(file)])
    assert found(output, secret) == []
    assert code == 1 and '"event": "command_failed"' in output and "app/pipeline.py:" in output
    assert saved(db) == (["failed"], 0)


def test_an_upload_that_fails(
    failing: None, db: Session, file: Path, secret: dict, make_account, tmp_path: Path
) -> None:
    account = make_account("uploader")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    log = tmp_path / "server.log"
    command = [sys.executable, "-m", "uvicorn", "main:app", "--port", str(port)]
    with log.open("w") as out:
        server = subprocess.Popen(command, cwd=BACKEND, env=environment(), stdout=out, stderr=out)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30) as web:
            for _ in range(100):
                try:
                    web.get("/api/health")
                    break
                except httpx.TransportError:
                    time.sleep(0.1)
            login = {"username": account.username, "password": account.password}
            assert web.post("/api/auth/login", json=login).status_code == 200
            cookies = {c.name: c.value for c in web.cookies.jar}
            mapping = suggest_mapping(file.read_text().splitlines()[0].split(","))
            form = {"mapping": json.dumps(mapping)}
            with file.open("rb") as content:
                answer = web.post("/api/batches", files={"file": (file.name, content)},
                                  data=form, cookies=cookies)  # fmt: skip
    finally:
        server.terminate()
        server.wait(10)
    output = log.read_text()
    private = secret | {
        "account password": account.password,
        "session": next(iter(cookies.values())),
    }
    assert found(output, private) == [] and found(answer.text, private) == []
    assert answer.status_code == 500 and '"event": "unhandled_error"' in output
    assert saved(db) == (["failed"], 0)


@pytest.fixture
def empty_database(db: Session) -> Iterator[str]:
    url = make_url(to_psycopg_url(os.environ["TEST_DATABASE_URL"]))
    server = make_engine(url.render_as_string(hide_password=False))
    drop = text("drop database if exists sar_failures with (force)")
    with server.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(drop)
        connection.execute(text("create database sar_failures"))
        yield url.set(database="sar_failures").render_as_string(hide_password=False)
        connection.execute(drop)


def test_a_migration_that_fails(empty_database: str, secret: dict) -> None:
    name = secret["customer"]
    engine = make_engine(empty_database)
    with engine.begin() as connection:
        connection.execute(
            text(
                "create function fail() returns event_trigger language plpgsql as $$ begin"
                " if exists (select from pg_event_trigger_ddl_commands()"
                " where object_identity = 'public.teams') then"
                f" raise exception 'row {name}' using detail = '{name}', hint = '{name}';"
                " end if; end $$"
            )
        )
        connection.execute(
            text("create event trigger fail on ddl_command_end execute function fail()")
        )
    code, output = run(MIGRATE, empty_database)
    assert found(output, secret) == []
    assert code != 0 and "P0001" in output and "migrations/versions/0008" in output
    with engine.connect() as connection:
        tables = "select count(*) from pg_tables where schemaname = 'public'"
        assert connection.scalar(text(tables)) == 0


@pytest.mark.parametrize("arguments", [["-m", "app.cli", "seed-sample-org"], MIGRATE])
@pytest.mark.parametrize("broken", ["wrong password", "a slash in the password"])
def test_a_login_that_fails(broken: str, arguments: list, secret: dict) -> None:
    url = make_url(os.environ["TEST_DATABASE_URL"])
    password = secret["password"] + ("/x" if broken.startswith("a slash") else "")
    login = f"{url.username}:{password}"
    address = f"postgresql://{login}@{url.host}:{url.port}/{url.database}"
    code, output = run(arguments, address)
    assert found(output, secret) == []
    assert code != 0 and "failed" in output


def test_ctrl_c_prints_no_traceback(
    db: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def interrupted(*_: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "run", interrupted)
    assert cli.main(["seed-sample-org"]) == 130
    assert capsys.readouterr().err == "Stopped before it finished.\n"
