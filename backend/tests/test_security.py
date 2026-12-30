"""Session limits, the SSO draft, the sign-in facts and the audit history."""

import socket
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import india_date
from app.core.database import get_engine
from app.models import AuditEvent, SessionLimits
from tests.conftest import Account, Clock
from tests.test_requests import device

URL = "/api/security"
DRAFT = {
    "protocol": "oidc",
    "issuer": "https://login.example.com/tenant",
    "client_id": "app-123",
    "email_domain": "Example.com",
    "notes": "Ask IT in January.",
}


@pytest.fixture
def admin(client: TestClient, make_account) -> Account:
    return make_account("admin", role="administrator")


@pytest.fixture
def office(client: TestClient, clock: Clock, admin: Account) -> TestClient:
    return device(client, admin)


def set_limits(client: TestClient, idle: int, total: int):
    return client.put(f"{URL}/limits", json={"idle_minutes": idle, "total_hours": total})


def signed_in(client: TestClient) -> bool:
    return client.get("/api/auth/me").status_code == 200


def test_a_shorter_idle_limit_ends_a_session_that_already_exists(
    client: TestClient, clock: Clock, account: Account, office: TestClient
) -> None:
    idle = device(client, account)
    clock.advance(minutes=20)
    assert signed_in(office)
    assert set_limits(office, 15, 12).status_code == 200
    assert not signed_in(idle)  # fine under the old limit
    assert signed_in(office)


def test_someone_who_keeps_working_is_not_signed_out(
    client: TestClient, clock: Clock, account: Account, office: TestClient
) -> None:
    set_limits(office, 15, 12)
    working = device(client, account)
    for _ in range(6):
        clock.advance(minutes=13)
        assert signed_in(working)
    clock.advance(minutes=15)
    assert not signed_in(working)


def test_a_shorter_total_limit_ends_a_session_however_busy_it_is(
    client: TestClient, clock: Clock, account: Account, office: TestClient
) -> None:
    busy = device(client, account)
    for _ in range(3):
        clock.advance(minutes=90)
        assert signed_in(busy)
        assert signed_in(office)
    assert set_limits(office, 120, 4).status_code == 200  # both are 4.5 hours old
    assert not signed_in(busy)
    assert not signed_in(office)
    fresh = device(client, account)
    clock.advance(minutes=119)
    assert signed_in(fresh)
    clock.advance(minutes=119)
    assert signed_in(fresh)
    clock.advance(minutes=2)
    assert not signed_in(fresh)


def test_the_limits_can_only_be_stricter_than_the_first_ones(
    db: Session, office: TestClient
) -> None:
    for idle, total in ((240, 12), (120, 24), (0, 12), (45, 8), (15, 0)):
        assert set_limits(office, idle, total).status_code == 422
    assert set_limits(office, 30, 8).status_code == 200
    assert set_limits(office, 30, 8).status_code == 200  # the same again records nothing
    [event] = db.scalars(select(AuditEvent).where(AuditEvent.action == "security.limits_changed"))
    assert event.details["idle_minutes"] == {"from": 120, "to": 30}
    saved = office.get(f"{URL}/settings").json()["limits"]
    assert (saved["idle_minutes"], saved["total_hours"]) == (30, 8)
    assert saved["updated_by"] == "Test User"
    assert db.get(SessionLimits, 1).idle_minutes == 30


def test_the_draft_is_only_saved_and_contacts_nobody(
    db: Session, client: TestClient, office: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    look_up = socket.getaddrinfo

    def refuse(host=None, *args, **kwargs):
        if host == get_engine().url.host:  # the database driver looks up its own address
            return look_up(host, *args, **kwargs)
        raise AssertionError("The draft tried to use the network.")

    for name in ("getaddrinfo", "create_connection"):
        monkeypatch.setattr(socket, name, refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    with pytest.raises(AssertionError):  # the trap itself works
        socket.create_connection(("example.com", 443))

    saved = office.put(f"{URL}/sso-draft", json=DRAFT)
    assert saved.status_code == 200
    draft = saved.json()["draft"]
    assert {name: draft[name] for name in DRAFT} == {**DRAFT, "email_domain": "example.com"}
    event = db.scalar(select(AuditEvent).where(AuditEvent.action == "security.sso_draft_changed"))
    assert "example.com" not in str(event.details)

    facts = office.get(f"{URL}/sign-in").json()
    assert (facts["password_sign_in"], facts["company_sign_in"]) == (True, False)
    login = client.post("/api/auth/login", json={"username": "a@example.com", "password": "x"})
    assert login.status_code == 401
    cleared = office.put(f"{URL}/sso-draft", json=dict.fromkeys(DRAFT, ""))
    assert cleared.json()["draft"]["issuer"] is None


@pytest.mark.parametrize(
    "change",
    [
        {"client_secret": "x"},
        {"protocol": "ldap"},
        {"issuer": "http://login.example.com"},
        {"issuer": "javascript:alert(1)"},
        {"email_domain": "someone@example.com"},
        {"email_domain": "example"},
    ],
)
def test_a_draft_that_is_refused(office: TestClient, change: dict) -> None:
    assert office.put(f"{URL}/sso-draft", json={**DRAFT, **change}).status_code == 422


def test_the_sign_in_page_tells_what_the_server_does(
    client: TestClient, make_account, account: Account, office: TestClient
) -> None:
    device(client, account)
    device(client, account)
    make_account("idle", role="analyst")
    facts = office.get(f"{URL}/sign-in").json()
    assert (facts["shortest_password"], facts["longest_password"]) == (8, 128)
    assert (facts["failures_allowed"], facts["failure_minutes"]) == (5, 15)
    assert facts["limits"]["idle_minutes"] == 120
    sessions = {user["username"]: user["active_sessions"] for user in facts["users"]}
    assert sessions == {"admin": 1, "tester": 2, "idle": 0}
    assert "password_hash" not in str(facts)


def test_the_history_filters_and_pages(
    db: Session, client: TestClient, clock: Clock, account: Account, office: TestClient
) -> None:
    device(client, account)
    office.post(f"/api/access/users/{account.user.id}/sign-out")
    today = india_date(clock.now)
    everything = office.get(f"{URL}/history").json()
    assert everything["total"] == 3
    assert everything["recorded_since"] == everything["events"][-1]["occurred_at"]
    assert everything["actions"] == ["auth.signed_in", "user.signed_out_everywhere"]

    def total(**filters) -> int:
        return office.get(f"{URL}/history", params=filters).json()["total"]

    assert total(person=str(account.user.id)) == 2  # what they did, and what was done to them
    assert total(action="auth.signed_in") == 2
    assert total(person=str(account.user.id), action="auth.signed_in") == 1
    assert total(first_day=today, last_day=today) == 3
    assert total(first_day=today + timedelta(days=1)) == 0
    assert total(last_day=today - timedelta(days=1)) == 0
    assert total(first_day="0001-01-01", last_day="9999-12-30") == 3
    assert office.get(f"{URL}/history", params={"last_day": "9999-12-31"}).status_code == 422
    assert office.get(f"{URL}/history", params={"page": 2}).json()["events"] == []
    assert office.get(f"{URL}/history", params={"first_day": "soon"}).status_code == 422
