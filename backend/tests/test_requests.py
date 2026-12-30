"""Access requests and My Profile."""

import threading

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.access import requests, roles
from app.core.clock import utc_now
from app.core.errors import AppError
from app.models import AccessRequest, AuditEvent, Role, User
from tests.conftest import Account, Clock
from tests.test_access_rules import held, role_id
from tests.test_login import try_login

URL = "/api/access/requests"
REASON = "I check the uploads every Monday."


def device(client: TestClient, account: Account) -> TestClient:
    """A browser of its own, signed in."""
    other = TestClient(client.app)
    account.sign_in(other)
    return other


@pytest.fixture
def seller(client: TestClient, make_account) -> Account:
    return make_account("seller", role="salesperson")


@pytest.fixture
def admin(client: TestClient, make_account) -> Account:
    return make_account("admin", role="administrator")


@pytest.fixture
def asking(client: TestClient, seller: Account) -> TestClient:
    return device(client, seller)


@pytest.fixture
def deciding(client: TestClient, admin: Account) -> TestClient:
    return device(client, admin)


def ask(client: TestClient, db: Session, role: str = "analyst", reason: str = REASON):
    return client.post(URL, json={"role_id": str(role_id(db, role)), "reason": reason})


def ask_and_get_url(client: TestClient, db: Session, role: str = "analyst") -> str:
    response = ask(client, db, role)
    assert response.status_code == 201
    return f"{URL}/{response.json()['requests'][0]['id']}"


def move(client: TestClient, url: str, action: str) -> int:
    form = None if action == "start" else {"note": "Not needed for your work."}
    return client.post(f"{url}/{action}", json=form).status_code


def status(db: Session) -> str:
    db.expire_all()
    return db.scalar(select(AccessRequest.status))


def test_approval_gives_the_role_at_once(
    db: Session, seller: Account, asking: TestClient, deciding: TestClient
) -> None:
    assert asking.get("/api/batches").status_code == 200  # the Dashboard uses this list too
    assert asking.post("/api/batches/preview").status_code == 403
    url = ask_and_get_url(asking, db)
    [seen] = deciding.get(URL).json()["requests"]
    assert (seen["requester_name"], seen["reason"]) == ("Test User", REASON)
    assert (seen["status"], seen["waits_for_me"], seen["can_decide"]) == ("pending", True, True)
    assert move(deciding, url, "start") == 204
    assert deciding.post(f"{url}/approve", json={}).status_code == 204
    assert held(db, seller) == {"salesperson", "analyst"}
    assert asking.post("/api/batches/preview").status_code == 422  # allowed, but has no file
    [mine] = asking.get(URL).json()["requests"]
    assert (mine["status"], mine["handled_by"], mine["can_decide"]) == (
        "approved", "Test User", False,
    )  # fmt: skip
    events = db.scalars(select(AuditEvent).where(AuditEvent.target_type == "access_request"))
    found = {event.action: event for event in events}
    assert set(found) == {"request.created", "request.in_progress", "request.approved"}
    assert not any(REASON in str(event.details) for event in found.values())


@pytest.mark.parametrize("path", [[], ["start"], ["start", "approve"], ["start", "reject"]])
def test_every_move_from_every_status(
    db: Session, asking: TestClient, deciding: TestClient, path: list[str]
) -> None:
    url = ask_and_get_url(asking, db)
    for action in path:
        assert move(deciding, url, action) == 204
    now = status(db)
    allowed = {"pending": {"start"}, "in_progress": {"approve", "reject"}}.get(now, set())
    for action in {"start", "approve", "reject"} - allowed:
        assert move(deciding, url, action) == 409
        assert status(db) == now


def test_what_a_request_needs(db: Session, make_account, client: TestClient, asking) -> None:
    assert ask(asking, db, reason="Too short").status_code == 422
    assert ask(asking, db, reason="          x          ").status_code == 422
    assert ask(asking, db, reason="x" * 501).status_code == 422
    assert "already have this role" in ask(asking, db, "salesperson").text
    assert ask(asking, db).status_code == 201
    assert "already have an open request" in ask(asking, db).text

    shared = device(client, make_account("shared", is_shared=True))
    refused = ask(shared, db, "administrator")
    assert refused.status_code == 409 and "A shared account can't have" in refused.text
    roles_shown = shared.get(f"{URL}/options").json()["roles"]
    options = {role["name"]: role["blocked_because"] for role in roles_shown}
    assert options["Analyst"] is None and "already" in options["Reviewer"]
    assert "shared account" in options["Administrator"] and "shared account" in options["Manager"]


def test_rejecting_needs_a_note_and_then_the_user_can_ask_again(
    db: Session, seller: Account, asking: TestClient, deciding: TestClient
) -> None:
    url = ask_and_get_url(asking, db)
    assert move(deciding, url, "start") == 204
    assert deciding.post(f"{url}/reject", json={"note": "  "}).status_code == 422
    assert deciding.post(f"{url}/reject", json={"note": "Ask your manager first."}).is_success
    [mine] = asking.get(URL).json()["requests"]
    assert mine["decision_note"] == "Ask your manager first."
    assert held(db, seller) == {"salesperson"}
    assert ask(asking, db).status_code == 201


def test_who_sees_and_who_decides(
    client: TestClient, db: Session, make_account, asking: TestClient, deciding: TestClient
) -> None:
    url = ask_and_get_url(asking, db)
    manager = device(client, make_account("manager", role="manager"))
    reviewer = device(client, make_account("reviewer"))
    stranger = device(client, make_account("stranger", role="analyst"))
    [seen] = reviewer.get(URL).json()["requests"]
    assert not seen["can_decide"] and move(reviewer, url, "start") == 403
    assert stranger.get(URL).json() == {"sees_all": False, "requests": []}
    assert reviewer.get(f"{URL}?mine=true").json()["requests"] == []

    # A manager can take it and reject it, but giving a role needs one more permission.
    assert move(manager, url, "start") == 204
    refused = manager.post(f"{url}/approve", json={})
    assert refused.json()["error"]["details"] == {"permission": "users.manage"}
    assert status(db) == "in_progress"
    kinds = [
        item["kind"] for item in deciding.get("/api/home").json()["attention"]["data"]["items"]
    ]
    assert "requests" not in kinds  # the manager has taken it
    items = manager.get("/api/home").json()["attention"]["data"]["items"]
    assert {"kind": "requests", "count": 1} in [
        {key: item[key] for key in ("kind", "count")} for item in items
    ]


def test_nobody_decides_their_own_request(
    client: TestClient, db: Session, make_account, deciding: TestClient
) -> None:
    manager = device(client, make_account("manager", role="manager"))
    url = ask_and_get_url(manager, db)
    assert not manager.get(URL).json()["requests"][0]["can_decide"]
    assert "decide your own request" in manager.post(f"{url}/start").text
    assert move(deciding, url, "start") == 204
    for action in ("approve", "reject"):
        assert move(manager, url, action) == 403
    assert status(db) == "in_progress"


def test_an_approval_that_would_break_a_rule_changes_nothing(
    client: TestClient, db: Session, make_account, admin, seller, asking, deciding
) -> None:
    keys = ["users.manage", "requests.decide", "access.view"]
    role = roles.add_role(db, admin.user, "Desk", "", keys, utc_now())
    clerk = make_account("clerk", role="salesperson")
    url = f"/api/access/users/{clerk.user.id}/roles"
    ids = [str(role.id), str(role_id(db, "salesperson"))]
    assert deciding.put(url, json={"role_ids": ids}).status_code == 200
    desk = device(client, clerk)
    request = ask_and_get_url(asking, db, "administrator")
    assert move(desk, request, "start") == 204
    refused = desk.post(f"{request}/approve", json={})
    assert "You can't give a permission you don't have" in refused.text
    assert (status(db), held(db, seller)) == ("in_progress", {"salesperson"})

    # The rules are checked again at that moment, not when the request was made.
    seller.user.is_shared = True
    db.commit()
    assert "shared account" in deciding.post(f"{request}/approve", json={}).text
    seller.user.is_shared, seller.user.is_active = False, False
    db.commit()
    assert "deactivated" in deciding.post(f"{request}/approve", json={}).text
    assert (status(db), held(db, seller)) == ("in_progress", {"salesperson"})


def test_two_people_deciding_at_once(
    db: Session, engine: Engine, make_account, admin: Account, seller: Account
) -> None:
    other = make_account("other-admin", role="administrator")
    ids = {role: role_id(db, role) for role in ("analyst", "manager")}
    for role in ids:
        wanted = db.get(Role, ids[role])
        request = requests.request_access(db, seller.user, wanted, REASON, utc_now())
        requests.start_review(db, admin.user, request.id, utc_now())
        ready, results = threading.Barrier(2), []

        def decide(approves: bool, actor_id, request_id=request.id, ready=ready, results=results):
            with Session(engine) as own:
                actor = own.get(User, actor_id)
                ready.wait()
                try:
                    if approves:
                        requests.approve(own, actor, request_id, None, utc_now())
                    else:
                        requests.reject(own, actor, request_id, "No.", utc_now())
                    results.append("done")
                except AppError as error:
                    results.append(error.code)

        actors = [(True, admin.user.id), (False, other.user.id)]
        threads = [threading.Thread(target=decide, args=args) for args in actors]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert sorted(results) == ["done", "request_changed"]
        db.expire_all()
        approved = db.get(AccessRequest, request.id).status == "approved"
        assert (role in held(db, seller)) == approved


def test_a_custom_role_with_an_open_request_stays(
    db: Session, admin: Account, asking: TestClient, deciding: TestClient
) -> None:
    role = roles.add_role(db, admin.user, "Auditor", "", ["data.view"], utc_now())
    sent = asking.post(URL, json={"role_id": str(role.id), "reason": REASON}).json()["requests"][0]
    assert deciding.delete(f"/api/access/roles/{role.id}").json()["error"]["code"] == "role_in_use"
    for action in ("start", "reject"):
        assert move(deciding, f"{URL}/{sent['id']}", action) == 204
    assert deciding.delete(f"/api/access/roles/{role.id}").status_code == 200
    assert asking.get(URL).json()["requests"][0]["target_name"] == "Auditor"
    assert db.scalar(select(Role).where(Role.name == "Auditor")) is None


def test_my_profile(client: TestClient, db: Session, clock: Clock, seller: Account) -> None:
    here, there = device(client, seller), device(client, seller)
    profile = here.get("/api/profile").json()
    assert (profile["username"], profile["other_sessions"]) == ("seller", 1)
    assert {p["key"]: p["from_roles"] for p in profile["permissions"]}["crm.edit"] == [
        "Salesperson"
    ]
    form = {"display_name": "New Name", "job_title": "", "contact_email": "new@example.com"}
    saved = here.patch("/api/profile", json=form).json()
    assert (saved["display_name"], saved["job_title"]) == ("New Name", None)
    assert saved["contact_email"] == "new@example.com"
    for extra in ({"username": "other"}, {"role_ids": []}, {"is_shared": True}):
        assert here.patch("/api/profile", json=form | extra).status_code == 422
    assert here.post("/api/profile/sign-out-others").json() == {"ended": 1}
    assert there.get("/api/auth/me").status_code == 401
    assert here.get("/api/auth/me").json()["display_name"] == "New Name"


def test_activity_shows_only_ones_own_events_in_pages(
    client: TestClient, db: Session, clock: Clock, seller: Account, admin: Account
) -> None:
    here = device(client, seller)
    empty_since = here.get("/api/profile/activity").json()["recorded_since"]
    device(client, admin)
    for _ in range(21):
        clock.advance(minutes=1)
        assert try_login(TestClient(client.app), "seller", seller.password).is_success
    first = here.get("/api/profile/activity").json()
    second = here.get("/api/profile/activity?page=2").json()
    assert (first["total"], len(first["events"]), len(second["events"])) == (22, 20, 2)
    times = [event["occurred_at"] for event in first["events"] + second["events"]]
    assert times == sorted(times, reverse=True)
    assert empty_since == first["recorded_since"] == times[-1]
    assert here.get("/api/profile/activity?page=0").status_code == 422


def test_a_shared_account_cannot_change_itself(client: TestClient, make_account) -> None:
    account = make_account("shared", is_shared=True)
    here, there = device(client, account), device(client, account)
    form = {"display_name": "Mine now"}
    password = {"current_password": account.password, "new_password": "another good one"}
    for response in (
        here.patch("/api/profile", json=form),
        here.post("/api/profile/sign-out-others"),
        here.post("/api/auth/password", json=password),
    ):
        assert (response.status_code, response.json()["error"]["code"]) == (403, "shared_account")
    assert there.get("/api/profile").json()["display_name"] == "Test User"
