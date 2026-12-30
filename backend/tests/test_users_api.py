"""Settings: users and roles through the API. test_access_rules.py tests the rules themselves."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Role, User
from tests.conftest import Account, Clock
from tests.test_login import try_login


@pytest.fixture
def admin(client: TestClient, make_account) -> Account:
    account = make_account("admin", role="administrator")
    account.sign_in(client)
    return account


def role_ids(db: Session, *keys: str) -> list[str]:
    return [str(db.scalar(select(Role.id).where(Role.key == key))) for key in keys]


def new_user(client: TestClient, db: Session, **changes):
    form = {
        "display_name": "New Person", "username": "New.Person", "job_title": "Sales",
        "role_ids": role_ids(db, "salesperson"),
    }  # fmt: skip
    return client.post("/api/access/users", json=form | changes)


def test_add_a_user_with_a_password_shown_once(
    client: TestClient, db: Session, admin: Account
) -> None:
    added = new_user(client, db)
    assert added.status_code == 201
    made = added.json()
    assert made["username"] == "new.person" and len(made["password"]) == 24 and made["must_change"]
    detail = client.get(f"/api/access/users/{made['user_id']}")
    listed = client.get("/api/access/users")
    for response in (detail, listed):
        assert made["password"] not in response.text
        assert "password_hash" not in response.text and "$argon2" not in response.text
    assert [r["name"] for r in detail.json()["roles"]] == ["Salesperson"]
    assert detail.json()["must_change_password"] and detail.json()["last_sign_in_at"] is None

    person = TestClient(client.app)
    assert try_login(person, "new.person", made["password"]).json()["must_change_password"]
    assert client.get(f"/api/access/users/{made['user_id']}").json()["active_sessions"] == 1


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"username": "ADMIN"}, 409),
        ({"username": "two words"}, 422),
        ({"display_name": "  "}, 422),
        ({"role_ids": []}, 422),
        ({"role_ids": ["00000000-0000-0000-0000-000000000000"]}, 422),
        ({"password": "chosen by someone else"}, 422),
    ],
)
def test_refused_new_users(
    client: TestClient, db: Session, admin: Account, changes: dict, status: int
) -> None:
    assert new_user(client, db, **changes).status_code == status
    assert len(client.get("/api/access/users").json()["users"]) == 1


def test_edit_and_who_sees_the_email(
    client: TestClient, db: Session, admin: Account, make_account
) -> None:
    person = make_account("person", role="salesperson")
    url = f"/api/access/users/{person.user.id}"
    form = {"display_name": "Renamed", "job_title": "Lead", "contact_email": "person@example.com"}
    assert client.patch(url, json=form).json()["contact_email"] == "person@example.com"
    assert client.patch(url, json=form | {"contact_email": "not an email"}).status_code == 422
    events = client.get(url).json()["events"]
    assert events[0]["action"] == "user.updated"
    assert events[0]["details"]["display_name"] == {"from": "Test User", "to": "Renamed"}
    assert events[0]["details"]["contact_email"] == "changed"  # the address itself is not kept

    viewer = TestClient(client.app)
    make_account("reviewer").sign_in(viewer)
    seen = viewer.get(url).json()
    assert (seen["contact_email"], seen["can_see_email"]) == (None, False)
    assert seen["locked_because"] == "View only"
    assert "person@example.com" not in viewer.get("/api/access/users").text


def test_boxes_left_blank_are_saved_as_not_set(
    client: TestClient, db: Session, admin: Account
) -> None:
    made = new_user(client, db, job_title="")
    assert made.status_code == 201
    url = f"/api/access/users/{made.json()['user_id']}"
    blank = {"display_name": "New Person", "job_title": " ", "contact_email": ""}
    saved = client.patch(url, json=blank).json()
    assert (saved["job_title"], saved["contact_email"]) == (None, None)
    # Both belong to one moment, so neither comes first. Saving nothing new adds no event.
    actions = {event["action"] for event in saved["events"]}
    assert actions == {"user.created", "user.roles_changed"}


def test_roles_apply_at_once_and_say_where_each_permission_comes_from(
    client: TestClient, db: Session, admin: Account, make_account
) -> None:
    person = make_account("person", role="salesperson")
    elsewhere = TestClient(client.app)
    person.sign_in(elsewhere)
    assert elsewhere.get("/api/batches").status_code == 200  # the Dashboard needs the list too
    assert elsewhere.post("/api/batches/preview").status_code == 403
    url = f"/api/access/users/{person.user.id}"
    both = {"role_ids": role_ids(db, "salesperson", "analyst")}
    detail = client.put(f"{url}/roles", json=both).json()
    sources = {p["key"]: p["from_roles"] for p in detail["permissions"]}
    assert sources["dashboard.view"] == ["Analyst", "Salesperson"]
    assert sources["data.upload"] == ["Analyst"] and sources["crm.edit"] == ["Salesperson"]
    assert elsewhere.post("/api/batches/preview").status_code == 422  # allowed, but has no file


def test_reset_sign_out_deactivate_and_reactivate(
    client: TestClient, db: Session, clock: Clock, admin: Account, make_account
) -> None:
    person = make_account("person", role="salesperson")
    elsewhere = TestClient(client.app)
    url = f"/api/access/users/{person.user.id}"
    person.sign_in(elsewhere)
    clock.advance(hours=3)  # that session is too old to count
    admin.sign_in(client)
    person.sign_in(elsewhere)
    assert client.get(url).json()["active_sessions"] == 1
    assert client.post(f"{url}/sign-out").json() == {"ended": 1}
    assert elsewhere.get("/api/auth/me").status_code == 401

    password = client.post(f"{url}/password").json()["password"]
    assert try_login(elsewhere, "person", person.password).status_code == 401
    assert try_login(elsewhere, "person", password).status_code == 200
    assert client.post(f"{url}/deactivate").status_code == 204
    assert elsewhere.get("/api/auth/me").status_code == 401
    assert try_login(elsewhere, "person", password).status_code == 401
    assert client.post(f"{url}/reactivate").status_code == 204
    assert try_login(elsewhere, "person", password).status_code == 200


def test_changes_the_rules_refuse(
    client: TestClient, db: Session, admin: Account, make_account
) -> None:
    mine = f"/api/access/users/{admin.user.id}"
    assert "your own account" in client.get(mine).json()["locked_because"]
    for path in ("/password", "/sign-out", "/deactivate"):
        assert client.post(mine + path).json()["error"]["code"] == "access_rule"
    sample = make_account("sample", is_sample=True)
    path = f"/api/access/users/{sample.user.id}/password"
    assert client.post(path).json()["error"]["code"] == "access_rule"
    missing = "/api/access/users/00000000-0000-0000-0000-000000000000"
    assert client.get(missing).status_code == 404


def test_custom_roles_through_the_api(
    client: TestClient, db: Session, admin: Account, make_account
) -> None:
    form = {"name": "Auditor", "description": "Looks only", "permissions": ["data.view"]}
    listed = client.post("/api/access/roles", json=form)
    assert listed.status_code == 201
    names = [role["name"] for role in listed.json()["roles"]]
    built_in = ["Administrator", "Manager", "Analyst", "Salesperson", "Reviewer"]
    assert names == [*built_in, "Auditor"]
    role = listed.json()["roles"][-1]
    assert not role["is_system"] and role["users"] == 0
    url = f"/api/access/roles/{role['id']}"
    assert client.post("/api/access/roles", json=form).status_code == 409
    unknown = form | {"name": "B", "permissions": ["data.delete"]}
    assert client.post("/api/access/roles", json=unknown).status_code == 422

    person = make_account("person", role="salesperson")
    body = {"role_ids": [role["id"]]}
    client.put(f"/api/access/users/{person.user.id}/roles", json=body)
    wanted = {"permissions": ["crm.view", "org.view"]}
    effect = client.post(f"{url}/preview", json=wanted).json()
    assert effect == {
        "people": 1,
        "gained": {"crm.view": 1, "org.view": 1},
        "lost": {"data.view": 1},
    }
    assert client.get("/api/access/roles").json()["roles"][-1]["permissions"] == ["data.view"]
    edited = client.put(url, json=form | wanted).json()["roles"][-1]
    assert edited["permissions"] == ["crm.view", "org.view"] and edited["users"] == 1
    assert client.delete(url).json()["error"]["code"] == "role_in_use"
    analyst = {"role_ids": role_ids(db, "analyst")}
    client.put(f"/api/access/users/{person.user.id}/roles", json=analyst)
    assert len(client.delete(url).json()["roles"]) == 5
    built_in_url = f"/api/access/roles/{analyst['role_ids'][0]}"
    assert client.delete(built_in_url).json()["error"]["code"] == "access_rule"
    assert db.scalar(select(User).where(User.username == "person")) is not None
