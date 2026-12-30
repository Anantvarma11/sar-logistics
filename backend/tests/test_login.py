import logging
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import cli
from app.access.permissions import BUILT_IN_ROLES
from app.auth.sessions import hash_token
from app.core.database import Base
from app.core.settings import get_settings
from app.main import create_app
from app.models import AuthSession, User
from tests.conftest import Account, Clock

COOKIE = "sar_session"


def try_login(client: TestClient, username: str, password: str):
    return client.post("/api/auth/login", json={"username": username, "password": password})


@pytest.fixture
def production(db: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_ORIGIN", "https://testserver")
    get_settings.cache_clear()
    yield TestClient(create_app(), base_url="https://testserver")
    get_settings.cache_clear()


def test_sign_in_and_out(client: TestClient, account: Account) -> None:
    response = try_login(client, "  TESTER ", account.password)
    assert response.status_code == 200
    me = response.json()
    assert [role["name"] for role in me.pop("roles")] == ["Reviewer"]
    assert set(me.pop("permissions")) == BUILT_IN_ROLES["reviewer"].permissions
    assert me == {
        "username": "tester",
        "display_name": "Test User",
        "is_shared": False,
        "must_change_password": False,
        "default_batch_id": None,
    }
    assert client.get("/api/auth/me").json() == response.json()

    old_token = client.cookies[COOKIE]
    assert client.post("/api/auth/logout").status_code == 204
    assert COOKIE not in client.cookies
    client.cookies.set(COOKIE, old_token)
    assert client.get("/api/auth/me").status_code == 401


def test_every_login_gets_a_new_token(client: TestClient, account: Account) -> None:
    account.sign_in(client)
    first = client.cookies[COOKIE]
    account.sign_in(client)
    assert client.cookies[COOKIE] != first


def test_all_wrong_logins_look_the_same(client: TestClient, account: Account, make_account) -> None:
    inactive = make_account("former", is_active=False)
    responses = [
        try_login(client, "nobody", account.password),
        try_login(client, account.username, "wrong password"),
        try_login(client, inactive.username, inactive.password),
    ]
    bodies = [r.json()["error"] for r in responses]
    for body in bodies:
        body.pop("request_id")
    assert [r.status_code for r in responses] == [401, 401, 401]
    assert bodies[0] == bodies[1] == bodies[2]
    assert not any("set-cookie" in r.headers for r in responses)


def test_an_unknown_username_still_checks_a_password_hash(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.auth import passwords

    checked = []
    real = passwords._hasher

    class Spy:
        def verify(self, password_hash: str, password: str) -> bool:
            checked.append(password_hash)
            return real.verify(password_hash, password)

    monkeypatch.setattr(passwords, "_hasher", Spy())
    assert try_login(client, "nobody", "anything").status_code == 401
    assert len(checked) == 1 and checked[0].startswith("$argon2id$")


@pytest.mark.parametrize("username", ["tester", "nobody"])
def test_sixth_failure_is_limited_until_the_window_passes(
    client: TestClient, clock: Clock, account: Account, username: str
) -> None:
    for _ in range(5):
        assert try_login(client, username, "wrong password").status_code == 401
        clock.advance(minutes=1)
    limited = try_login(client, username, account.password)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "600"  # 15 minutes after the first failure

    clock.advance(minutes=10)
    if username == account.username:
        assert try_login(client, username, account.password).status_code == 200


def test_another_client_can_still_sign_in(client: TestClient, account: Account) -> None:
    for _ in range(5):
        try_login(client, account.username, "wrong password")
    assert try_login(client, account.username, account.password).status_code == 429
    elsewhere = TestClient(client.app, client=("203.0.113.9", 50000))
    assert try_login(elsewhere, account.username, account.password).status_code == 200


def test_client_address_header_is_trusted_only_in_production(
    client: TestClient, account: Account
) -> None:
    for number in range(5):
        client.headers["x-vercel-forwarded-for"] = f"203.0.113.{number}"
        try_login(client, account.username, "wrong password")
    client.headers["x-vercel-forwarded-for"] = "203.0.113.99"
    assert try_login(client, account.username, account.password).status_code == 429


def test_production_limits_by_the_hosts_address_header(
    production: TestClient, account: Account
) -> None:
    production.headers["x-vercel-forwarded-for"] = "203.0.113.1"
    for _ in range(5):
        try_login(production, account.username, "wrong password")
    assert try_login(production, account.username, account.password).status_code == 429
    production.headers["x-vercel-forwarded-for"] = "203.0.113.2"
    assert try_login(production, account.username, account.password).status_code == 200


def test_nothing_secret_is_stored_returned_or_logged(
    client: TestClient, db: Session, account: Account, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    logging.getLogger("sar").propagate = True
    wrong = "a-wrong-password-value"
    responses = [
        try_login(client, account.username, wrong),
        try_login(client, account.username, account.password),
        client.post("/api/auth/login", json={"username": "", "password": wrong}),
        client.post("/api/auth/login", json={"username": "x", "password": wrong * 50}),
        client.get("/api/auth/me"),
    ]
    assert [r.status_code for r in responses] == [401, 200, 422, 422, 200]
    token = client.cookies[COOKIE]

    stored = ""
    for table in Base.metadata.sorted_tables:
        rows = db.execute(text(f"SELECT t::text FROM {table.name} t")).scalars()
        stored += "\n".join(rows)
    returned = "\n".join(r.text for r in responses)
    for secret in (account.password, wrong, token):
        assert secret not in stored
        assert secret not in returned
        assert secret not in caplog.text
    assert caplog.text
    assert "testclient" not in stored  # the visitor's address
    assert account.user.password_hash.startswith("$argon2id$v=19$m=19456,t=2,p=1$")
    assert db.scalars(select(AuthSession.token_hash)).all() == [hash_token(token)]


def test_production_cookie_flags_and_hidden_docs(production: TestClient, account: Account) -> None:
    response = try_login(production, account.username, account.password)
    name_and_value, *flags = response.headers["set-cookie"].split("; ")
    assert name_and_value.startswith("__Host-sar_session=")
    assert {f.lower() for f in flags} == {
        "httponly", "max-age=43200", "path=/", "samesite=lax", "secure",
    }  # fmt: skip
    assert production.get("/api/auth/me").status_code == 200
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert production.get(path).status_code == 404


def test_requests_from_another_site_are_rejected(client: TestClient, account: Account) -> None:
    body = {"username": account.username, "password": account.password}
    foreign = {"Origin": "https://evil.example"}
    assert client.post("/api/auth/login", json=body, headers=foreign).status_code == 403
    own = {"Origin": "http://testserver"}
    assert client.post("/api/auth/login", json=body, headers=own).status_code == 200
    for origin in ("https://evil.example", "null", "http://testserver.evil.example"):
        assert client.post("/api/auth/logout", headers={"Origin": origin}).status_code == 403
    assert client.get("/api/auth/me").status_code == 200


def answer_prompts(monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
    remaining = iter(answers)
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(remaining))


def test_create_user_command(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    create = ["create-user", "--username", "Reviewer"]
    answer_prompts(monkeypatch, "seven77")
    assert cli.main(create) == 1
    answer_prompts(monkeypatch, "sixteen-letters!", "sixteen-letters?")
    assert cli.main(create) == 1
    assert db.scalar(select(User)) is None

    answer_prompts(monkeypatch, "sixteen-letters!", "sixteen-letters!")
    assert cli.main(create) == 0
    assert try_login(client, "reviewer", "sixteen-letters!").status_code == 200
    assert cli.main(create) == 1  # the name is taken
    printed = capsys.readouterr()
    assert "sixteen-letters" not in printed.out + printed.err


def test_set_password_ends_existing_sessions(
    client: TestClient, account: Account, monkeypatch: pytest.MonkeyPatch
) -> None:
    account.sign_in(client)
    answer_prompts(monkeypatch, "a-brand-new-password", "a-brand-new-password")
    assert cli.main(["set-password", "--username", account.username]) == 0
    assert client.get("/api/auth/me").status_code == 401
    assert try_login(client, account.username, account.password).status_code == 401
    assert try_login(client, account.username, "a-brand-new-password").status_code == 200
