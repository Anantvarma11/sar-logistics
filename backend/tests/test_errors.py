"""Input the database refuses, and saves that collide, get a clear answer and not a 500."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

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
