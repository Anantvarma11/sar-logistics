"""Production connects only to a database server that proves who it is."""

import os
from collections.abc import Callable

import certifi
import pytest
from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import make_url, text
from sqlalchemy.exc import OperationalError

from app import cli
from app.core.database import get_engine
from app.core.settings import Settings
from app.main import create_app
from tests.conftest import BACKEND
from tests.tls_postgres import TlsPostgres

SECRET = "not-to-be-shown"
LOGIN = f"someone:{SECRET}"
PLAIN = f"postgresql://{LOGIN}@db.example.com/app"


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?sslmode=disable",
        "?sslmode=require&channel_binding=require",
        "?sslmode=prefer&channel_binding=disable&gssencmode=require&sslrootcert=/tmp/other.pem",
        "?hostaddr=10.0.0.1&host=/tmp&service=other&sslcrl=/tmp/x",
    ],
)
def test_production_replaces_whatever_the_address_asks_for(
    use_production: Callable[..., None], query: str
) -> None:
    use_production(PLAIN + query)
    settings = Settings()
    for address in (settings.database_url, settings.database_url_unpooled):
        url = make_url(address)
        assert (url.host, url.password) == ("db.example.com", SECRET)
        assert dict(url.query) == {
            "sslmode": "verify-full",
            "channel_binding": "require",
            "gssencmode": "disable",
            "sslrootcert": certifi.where(),
        }


def test_options_that_change_no_security_are_kept(use_production: Callable[..., None]) -> None:
    use_production(PLAIN + "?connect_timeout=5&options=endpoint%3Dsome-name")
    query = make_url(Settings().database_url).query
    assert (query["connect_timeout"], query["options"]) == ("5", "endpoint=some-name")


def test_development_stays_as_it_is(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", PLAIN)
    assert Settings().database_url == PLAIN.replace("postgresql://", "postgresql+psycopg://")


@pytest.mark.parametrize("problem", ["no file", "empty file", "no host", "not an address"])
def test_production_does_not_start_without_the_check(
    use_production: Callable[..., None], monkeypatch: pytest.MonkeyPatch, tmp_path, problem: str
) -> None:
    address = {"no host": f"postgresql://{LOGIN}@/app", "not an address": SECRET}
    use_production(address.get(problem, PLAIN))
    if problem == "no file":
        monkeypatch.setattr(certifi, "where", lambda: str(tmp_path / "missing.pem"))
    if problem == "empty file":
        (tmp_path / "empty.pem").touch()
        monkeypatch.setattr(certifi, "where", lambda: str(tmp_path / "empty.pem"))
    with pytest.raises(ValidationError) as error:
        create_app()
    assert SECRET not in str(error.value)


def test_a_missing_setting_does_not_print_the_others(
    use_production: Callable[..., None], monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    use_production(PLAIN)
    monkeypatch.chdir(tmp_path)  # so that a local .env can't supply the setting
    monkeypatch.delenv("APP_ORIGIN")
    with pytest.raises(ValidationError) as error:
        Settings()
    assert "app_origin" in str(error.value) and SECRET not in str(error.value)


def test_a_trusted_certificate_with_the_right_name_connects(
    use_production: Callable[..., None], trusted: TlsPostgres
) -> None:
    use_production(trusted.address(query="?sslmode=disable"))
    with get_engine().connect() as connection:
        query = "select ssl from pg_stat_ssl where pid = pg_backend_pid()"
        assert connection.scalar(text(query)) is True


def cannot_connect(message: str) -> None:
    with pytest.raises(OperationalError, match=message):
        get_engine().connect()


def test_the_wrong_name_is_refused(
    use_production: Callable[..., None], trusted: TlsPostgres
) -> None:
    use_production(trusted.address(host="127.0.0.1"))
    cannot_connect("does not match host name")


def test_an_unknown_authority_is_refused(
    use_production: Callable[..., None], tls_server: TlsPostgres
) -> None:
    use_production(tls_server.address())  # the real list of authorities, without the test's own
    cannot_connect("certificate verify failed")


def test_a_server_without_tls_is_refused(use_production: Callable[..., None]) -> None:
    use_production(os.environ["TEST_DATABASE_URL"])
    cannot_connect("does not support SSL")


def test_migrations_commands_and_the_website_all_use_the_check(
    use_production: Callable[..., None],
    tls_server: TlsPostgres,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tls_server.run("create database everything")
    address = tls_server.address("everything", query="?sslmode=disable")
    use_production(address)
    migrations = Config(str(BACKEND / "alembic.ini"))
    seed = ["seed-sample-org"]

    def health() -> int:
        return TestClient(create_app()).get("/api/health").status_code

    cannot_connect("certificate verify failed")
    with pytest.raises(CommandError, match="OperationalError"):
        command.upgrade(migrations, "head")
    assert cli.main(seed) == 1 and "The command failed" in capsys.readouterr().err
    assert health() == 503

    monkeypatch.setattr(certifi, "where", lambda: tls_server.authority)
    use_production(address)
    command.upgrade(migrations, "head")
    assert cli.main(seed) == 0 and "all samples" in capsys.readouterr().out
    assert health() == 200
    tls_server.run("drop database everything with (force)")
