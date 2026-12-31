"""Tests run against a real Postgres database that is separate from the app's."""

import os
import secrets
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import certifi
import pytest
from dotenv import dotenv_values
from sqlalchemy import Engine, make_url, select, text
from sqlalchemy.orm import Session

BACKEND = Path(__file__).parents[1]


def _choose_test_database() -> str:
    """Point the app at the test database before any app module is imported."""
    configured = {**dotenv_values(BACKEND / ".env"), **os.environ}
    test_url = configured.get("TEST_DATABASE_URL")
    if not test_url:
        pytest.exit("Set TEST_DATABASE_URL before running the tests.", returncode=1)
    for name in ("DATABASE_URL", "DATABASE_URL_UNPOOLED"):
        app_url = configured.get(name)
        if app_url and _same_database(app_url, test_url):
            pytest.exit(f"TEST_DATABASE_URL must differ from {name}.", returncode=1)
    os.environ.update(
        TEST_DATABASE_URL=test_url,  # some tests read it, and it may be only in .env
        DATABASE_URL=test_url,
        DATABASE_URL_UNPOOLED=test_url,
        APP_ENV="test",
        APP_ORIGIN="http://testserver",
    )
    return test_url


def _same_database(first: str, second: str) -> bool:
    a, b = make_url(first), make_url(second)
    return (a.host, a.port or 5432, a.database) == (b.host, b.port or 5432, b.database)


_choose_test_database()

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.auth.passwords import hash_password  # noqa: E402
from app.core.clock import utc_now  # noqa: E402
from app.core.database import Base, get_engine  # noqa: E402
from app.core.settings import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ProjectAccess, Role, User, UserRole  # noqa: E402
from app.org.projects import REVIEW_PROJECT_ID  # noqa: E402
from tests.tls_postgres import TlsPostgres, tls_postgres  # noqa: E402


@pytest.fixture(scope="session")
def engine() -> Engine:
    """Build the schema with the real migrations, so the tests check those too."""
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
    return engine


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    # The built-in roles come from a migration, so they stay. TRUNCATE is also the only way to empty
    # the audit history, because a trigger refuses DELETE.
    kept = {"roles", "role_permissions", "projects"}
    names = ", ".join(t.name for t in Base.metadata.sorted_tables if t.name not in kept)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {names} CASCADE"))
        connection.execute(text("DELETE FROM roles WHERE NOT is_system"))
        # What the migrations put there, as it was.
        project = {"id": REVIEW_PROJECT_ID, "name": "Sales and Operations Review"}
        connection.execute(text("DELETE FROM projects WHERE id <> :id"), project)
        connection.execute(text("UPDATE projects SET name = :name, is_active = true"), project)
        connection.execute(
            text(
                "INSERT INTO organization_profile (id, display_name, updated_at)"
                " VALUES (1, 'SAR Group', now())"
            )
        )
        limits = "INSERT INTO session_limits (id, idle_minutes, total_hours) VALUES (1, 120, 12)"
        connection.execute(text(limits))
        connection.execute(text("INSERT INTO sso_draft (id) VALUES (1)"))
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture(scope="session")
def tls_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TlsPostgres]:
    with tls_postgres(tmp_path_factory.mktemp("tls")) as server:
        yield server


@pytest.fixture
def use_production(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., None]]:
    """Sets the production settings to these addresses, as the environment would."""

    def use(address: str, direct: str | None = None) -> None:
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("APP_ORIGIN", "https://testserver")
        monkeypatch.setenv("DATABASE_URL", address)
        monkeypatch.setenv("DATABASE_URL_UNPOOLED", direct or address)
        get_settings.cache_clear()
        get_engine.cache_clear()

    yield use
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture
def trusted(tls_server: TlsPostgres, monkeypatch: pytest.MonkeyPatch) -> TlsPostgres:
    monkeypatch.setattr(certifi, "where", lambda: tls_server.authority)
    return tls_server


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@dataclass
class Clock:
    """The time the app sees. Tests move it instead of waiting."""

    now: datetime

    def advance(self, **amount: float) -> None:
        self.now += timedelta(**amount)


@pytest.fixture
def clock(client: TestClient) -> Clock:
    clock = Clock(utc_now())
    app.dependency_overrides[utc_now] = lambda: clock.now
    return clock


@dataclass(frozen=True)
class Account:
    user: User
    username: str
    password: str

    def sign_in(self, client: TestClient) -> None:
        body = {"username": self.username, "password": self.password}
        assert client.post("/api/auth/login", json=body).status_code == 200


@pytest.fixture
def make_account(db: Session) -> Callable[..., Account]:
    """Create users with throwaway passwords that exist only while the test runs."""

    def make(
        username: str = "tester",
        is_active: bool = True,
        role: str = "reviewer",
        project: bool = True,
        **details,
    ) -> Account:
        password = secrets.token_urlsafe(18)
        user = User(
            username=username,
            display_name="Test User",
            password_hash=hash_password(password),
            is_active=is_active,
            created_at=utc_now(),
            password_changed_at=utc_now(),
            **details,
        )
        db.add(user)
        db.flush()
        role_id = db.scalar(select(Role.id).where(Role.key == role))
        db.add(UserRole(user_id=user.id, role_id=role_id, granted_at=utc_now()))
        if project:  # like every account that existed before projects did
            access = {"user_id": user.id, "granted_at": utc_now()}
            db.add(ProjectAccess(project_id=REVIEW_PROJECT_ID, **access))
        db.commit()
        return Account(user, username, password)

    return make


@pytest.fixture
def account(make_account: Callable[..., Account]) -> Account:
    return make_account()


@pytest.fixture
def signed_in(client: TestClient, account: Account) -> TestClient:
    account.sign_in(client)
    return client
