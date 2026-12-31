"""Input the database refuses, and saves that collide, get a clear answer and not a 500."""

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as StillWaiting

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import utc_now
from app.core.database import get_db
from app.main import app
from app.models import BusinessUnit, MutedNotice, Role, User
from app.org.schemas import ProfileForm
from tests.test_pipeline import WORKBOOK, load
from tests.test_requests import device


@pytest.fixture
def admin(client: TestClient, make_account) -> TestClient:
    return device(client, make_account("admin", role="administrator"))


def test_a_nul_character_is_refused_everywhere(admin: TestClient, db: Session) -> None:
    """Postgres can't store it. Each of these once answered 500."""
    batch = load(db, WORKBOOK).batch.id
    profile = admin.get("/api/org/profile").json()
    website = {k: v for k, v in profile.items() if k in ProfileForm.model_fields}
    website["website"] = "https://a\x00b"
    role = {"name": "Helper", "description": "a\x00b", "permissions": ["crm.view"]}
    answers = {
        "login": admin.post("/api/auth/login", json={"username": "a\x00b", "password": "x"}),
        "role": admin.post("/api/access/roles", json=role),
        "website": admin.put("/api/org/profile", json=website),
        "search": admin.get(f"/api/batches/{batch}/records?search=%00"),
        "history": admin.get("/api/security/history?action=%00"),
    }
    assert {name: answer.status_code for name, answer in answers.items()} == dict.fromkeys(
        answers, 422
    )
    assert all("\\u0000" not in answer.text for answer in answers.values())


def test_the_second_of_two_equal_saves_is_told_about_the_first(
    admin: TestClient, db: Session
) -> None:
    """The first save is made but not committed, so the second one can't see it and has to wait."""
    me = db.scalar(select(User.id).where(User.username == "admin"))
    roles = [str(db.scalar(select(Role.id).where(Role.key == "analyst")))]
    now = utc_now()
    times = {"created_at": now, "password_changed_at": now}
    user = User(username="twin", display_name="Twin", password_hash="x", **times)
    races = [
        (user, "POST", "/api/access/users",
         {"username": "twin", "display_name": "Twin", "role_ids": roles}),
        (BusinessUnit(name="Twin", is_active=True, created_at=now), "POST", "/api/org/units",
         {"name": "Twin", "is_active": True}),
        (MutedNotice(user_id=me, kind="my_request"), "PUT", "/api/notices/switches/my_request",
         {"is_on": False}),
    ]  # fmt: skip
    for first, method, path, body in races:
        db.add(first)
        db.flush()
        with ThreadPoolExecutor(1) as pool:
            second = pool.submit(admin.request, method, path, json=body)
            with pytest.raises(StillWaiting):
                second.result(timeout=0.7)
            db.commit()
            answer = second.result(timeout=10)
        assert answer.status_code == 409, path
        assert answer.json()["error"]["code"] == "saved_at_the_same_time"
    assert db.scalar(select(func.count()).where(User.username == "twin")) == 1


def test_other_database_refusals_stay_a_500(client: TestClient) -> None:
    """A broken rule that isn't about two equal saves is a fault in the app, and must be logged."""

    class Broken(Exception):
        sqlstate = "23514"

    class BrokenSession:
        def execute(self, *_: object) -> None:
            raise IntegrityError("INSERT", {}, Broken("private value"))

        scalar = scalars = execute

    app.dependency_overrides[get_db] = BrokenSession
    answer = client.post("/api/auth/login", json={"username": "a", "password": "b"})
    assert answer.status_code == 500 and "private" not in answer.text
