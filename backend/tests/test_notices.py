"""Notices: who is told, about what, and what the switches do."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notice
from tests.conftest import Account
from tests.test_access_rules import role_id
from tests.test_requests import ask, ask_and_get_url, device, move

URL = "/api/notices"


@pytest.fixture
def admin(client: TestClient, make_account) -> Account:
    return make_account("admin", role="administrator")


@pytest.fixture
def office(client: TestClient, admin: Account) -> TestClient:
    return device(client, admin)


@pytest.fixture
def seller(make_account) -> Account:
    return make_account("seller", role="salesperson")


@pytest.fixture
def asking(client: TestClient, seller: Account) -> TestClient:
    return device(client, seller)


def texts(client: TestClient) -> list[str]:
    return [notice["text"] for notice in client.get(URL).json()["notices"]]


def test_a_request_tells_the_deciders_and_then_only_the_person_who_asked(
    db: Session, client: TestClient, make_account, office: TestClient, asking: TestClient
) -> None:
    manager = device(client, make_account("manager", role="manager"))
    viewer = device(client, make_account("viewer"))  # sees requests and decides none
    gone = make_account("gone", role="administrator", is_active=False)
    url = ask_and_get_url(asking, db)
    waiting = "Test User asks for the Analyst role."
    assert texts(office) == texts(manager) == [waiting]
    assert texts(viewer) == texts(asking) == []
    assert db.scalar(select(Notice).where(Notice.user_id == gone.user.id)) is None

    move(office, url, "start")
    office.post(f"{url}/approve", json={"note": "A private note"})
    assert set(texts(asking)) == {
        "Your request for the Analyst role is In Progress.",
        "Your request for the Analyst role is Approved.",
        "Your roles changed: added Analyst.",
    }
    assert texts(office) == [waiting]  # not told about their own decision
    assert "private note" not in str(asking.get(URL).json())


def test_a_refused_change_leaves_no_notice(
    db: Session, client: TestClient, make_account, asking: TestClient
) -> None:
    """A manager can't approve a role, so the whole move is undone, the notice too."""
    manager = device(client, make_account("manager", role="manager"))
    url = ask_and_get_url(asking, db)
    move(manager, url, "start")
    assert manager.post(f"{url}/approve", json={}).status_code == 403
    assert texts(asking) == ["Your request for the Analyst role is In Progress."]


def test_support_notices_go_to_the_other_side(
    client: TestClient, make_account, office: TestClient, asking: TestClient
) -> None:
    second = device(client, make_account("second", role="administrator"))
    form = {"category": "data", "subject": "A secret", "description": "Something private is wrong"}
    request = asking.post("/api/support", json=form).json()
    url = f"/api/support/{request['id']}"
    assert texts(office) == texts(second) == ["Test User's support request is new."]
    office.post(f"{url}/start")
    office.post(f"{url}/messages", json={"message": "Which job?"})
    assert set(texts(asking)) == {
        "Your support request is In Progress.",
        "Your support request has a new message.",
    }
    asking.post(f"{url}/messages", json={"message": "The first one."})
    assert "Test User's support request has a new message." in texts(office)
    assert len(texts(second)) == 1  # someone else has it now
    office.post(f"{url}/resolve")
    asking.post(f"{url}/reopen", json={"message": "It is back."})
    assert "Test User's support request was opened again." in texts(office)
    assert "secret" not in str(office.get(URL).json())


def test_switches_are_respected_and_account_notices_cannot_be_switched_off(
    db: Session, seller: Account, office: TestClient, asking: TestClient
) -> None:
    kinds = {s["kind"]: s for s in asking.get(URL).json()["switches"]}
    assert set(kinds) == {"my_request", "my_support", "account"}
    assert len(office.get(URL).json()["switches"]) == 5
    switch = f"{URL}/switches"
    for _ in range(2):
        assert asking.put(f"{switch}/my_request", json={"is_on": False}).status_code == 204
    assert asking.put(f"{switch}/account", json={"is_on": False}).status_code == 422
    assert asking.put(f"{switch}/anything", json={"is_on": False}).status_code == 404
    url = ask_and_get_url(asking, db)
    move(office, url, "start")
    move(office, url, "reject")
    assert texts(asking) == []
    office.put(
        f"/api/access/users/{seller.user.id}/roles",
        json={"role_ids": [str(role_id(db, "analyst"))]},
    )
    assert texts(asking) == ["Your roles changed: added Analyst; removed Salesperson."]
    asking.put(f"{switch}/my_request", json={"is_on": True})
    move(office, ask_and_get_url(asking, db, "manager"), "start")
    assert len(texts(asking)) == 2


def test_reading_changes_only_your_own(
    db: Session, client: TestClient, seller: Account, office: TestClient, asking: TestClient
) -> None:
    ask(asking, db)
    office.put(f"/api/access/users/{seller.user.id}/roles", json={"role_ids": []})
    [theirs] = office.get(URL).json()["notices"]
    assert asking.post(f"{URL}/read", json={"id": theirs["id"]}).status_code == 204
    assert office.get(f"{URL}/unread").json() == {"unread": 1}
    assert asking.get(f"{URL}/unread").json() == {"unread": 1}
    asking.post(f"{URL}/read", json={})
    assert asking.get(f"{URL}/unread").json() == {"unread": 0}
    assert office.get(f"{URL}/unread").json() == {"unread": 1}
    office.post(f"{URL}/read", json={"id": theirs["id"]})
    assert office.get(f"{URL}/unread").json() == {"unread": 0}


def test_password_and_account_status(
    client: TestClient, seller: Account, office: TestClient, asking: TestClient
) -> None:
    new = "a much better sentence"
    form = {"current_password": seller.password, "new_password": new}
    assert asking.post("/api/auth/password", json=form).status_code == 200
    user = f"/api/access/users/{seller.user.id}"
    office.post(f"{user}/deactivate")
    office.post(f"{user}/reactivate")
    asking.post("/api/auth/login", json={"username": "seller", "password": new})
    assert set(texts(asking)) == {
        "Your password was changed.",
        "Your account was deactivated.",
        "Your account was reactivated.",
    }
