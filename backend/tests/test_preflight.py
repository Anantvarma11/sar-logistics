"""The look at a database before its first migration."""

import re
import uuid
from collections.abc import Callable

import pytest

from app import preflight
from tests.tls_postgres import TlsPostgres


@pytest.fixture
def look(use_production, trusted: TlsPostgres, capsys):
    """Makes a new database, prepares it, and returns what the check prints about it."""

    def run(*statements: str, code: int = 1) -> str:
        name = f"look_{uuid.uuid4().hex[:8]}"
        trusted.run(f"create database {name}")
        for statement in statements:
            trusted.run(statement, name)
        use_production(trusted.address(name))
        try:
            assert preflight.main() == code
        finally:
            trusted.run(f"drop database {name} with (force)")
        printed = capsys.readouterr().out
        assert trusted.password not in printed and "localhost" not in printed
        return printed

    return run


def last_line(printed: str) -> str:
    return printed.strip().splitlines()[-1]


def test_an_empty_database_is_clear(look: Callable[..., str]) -> None:
    printed = look(code=0)
    assert last_line(printed) == "CLEAR TO MIGRATE"
    assert "Verified certificate: yes, on both" in printed
    assert "Read-only transaction: yes" in printed
    assert "Both addresses reach the same database: yes" in printed
    assert re.search(r"Database: look_\w+\nRole: postgres\n", printed)


@pytest.mark.parametrize(
    ("statement", "shown"),
    [
        ("create schema hidden", "schema hidden"),
        ("create schema hidden; create table hidden.kept (id int)", "table hidden.kept"),
        ("create view seen as select 1 as one", "view public.seen"),
        ("create materialized view seen as select 1 as one", "materialized view public.seen"),
        ("create sequence counted", "sequence public.counted"),
        ("create function f() returns int language sql as 'select 1'", "function public.f()"),
        ("create type mood as enum ('good')", "type public.mood"),
        ("create extension hstore", "extension hstore"),
        ("select lo_create(0)", "large object "),
        ("create table pg_catalog_like (id int)", "table public.pg_catalog_like"),
        (
            "create table t (id int); create trigger watch before update on t"
            " for each row execute function suppress_redundant_updates_trigger()",
            "trigger watch on public.t",
        ),
    ],
)
def test_anything_already_there_stops_it(
    look: Callable[..., str], statement: str, shown: str
) -> None:
    printed = look(statement)
    assert shown in printed
    assert last_line(printed).startswith("STOP: ") and "it isn't empty" in last_line(printed)


def test_an_old_migration_is_found_in_any_schema(look: Callable[..., str]) -> None:
    printed = look(
        "create schema old",
        "create table old.alembic_version (version_num text)",
        "insert into old.alembic_version values ('0003')",
    )
    assert "old.alembic_version: 0003" in printed
    assert "migrations have run here before" in last_line(printed)


def test_objects_of_neons_own_role_are_listed_but_do_not_stop_it(
    look: Callable[..., str], trusted: TlsPostgres
) -> None:
    trusted.run("create role cloud_admin")
    printed = look("create schema neon authorization cloud_admin", code=0)
    assert "Made by Neon's own role cloud_admin: 1\n  schema neon" in printed
    assert "Judge the objects made by Neon yourself" in printed
    assert last_line(printed) == "CLEAR TO MIGRATE"


def test_another_database_stops_it(look: Callable[..., str], trusted: TlsPostgres) -> None:
    trusted.run("create database someone_elses")
    try:
        printed = look()
    finally:
        trusted.run("drop database someone_elses")
    assert "database someone_elses" in printed and last_line(printed).startswith("STOP: ")


def test_two_addresses_to_different_databases_stop_it(
    use_production, trusted: TlsPostgres, capsys
) -> None:
    use_production(trusted.address("postgres"), direct=trusted.address("template1"))
    assert preflight.main() == 1
    printed = capsys.readouterr().out
    assert "same database: NOT PROVEN" in printed
    assert "may lead to different databases" in last_line(printed)


def test_problems_are_explained_without_the_address(
    use_production, tls_server: TlsPostgres, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    def stopped(*addresses: str) -> str:
        use_production(*addresses)
        assert preflight.main() == 1
        printed = capsys.readouterr().out
        assert not any(part in printed for part in (tls_server.password, "localhost", "127.0.0.1"))
        return last_line(printed)

    assert "isn't from a trusted authority" in stopped(tls_server.address())
    monkeypatch.setattr("certifi.where", lambda: tls_server.authority)
    assert "for another server" in stopped(tls_server.address(host="127.0.0.1"))
    assert "doesn't exist" in stopped(tls_server.address("missing"))
    wrong = tls_server.address().replace(tls_server.password, "wrong")
    assert "role or password is wrong" in stopped(tls_server.address(), wrong)
    assert "direct address" in stopped(tls_server.address(), wrong)
    monkeypatch.setenv("APP_ENV", "development")
    assert preflight.main() == 1
    assert "APP_ENV isn't production" in capsys.readouterr().out
