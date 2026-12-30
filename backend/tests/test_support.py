"""Support requests: who sees them, how they move, and that messages stay plain text."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent, SupportRequest
from app.validation.rules import RULES
from tests.conftest import Account
from tests.test_requests import device

URL = "/api/support"
FORM = {
    "category": "data",
    "subject": "A total looks low",
    "description": "August looks low.\n<script>alert('x')</script> <b>Why?</b>",
    "related_page": "/dashboard",
}


@pytest.fixture
def asking(client: TestClient, make_account) -> TestClient:
    return device(client, make_account("seller", role="salesperson"))


@pytest.fixture
def helping(client: TestClient, make_account) -> TestClient:
    return device(client, make_account("admin", role="administrator"))


def create(client: TestClient, **changes) -> str:
    response = client.post(URL, json=FORM | changes)
    assert response.status_code == 201
    return f"{URL}/{response.json()['id']}"


def act(client: TestClient, url: str, action: str) -> int:
    form = {"message": "It happened again."} if action in ("messages", "reopen") else None
    return client.post(f"{url}/{action}", json=form).status_code


def test_one_request_from_both_sides(db: Session, asking: TestClient, helping: TestClient) -> None:
    url = create(asking)
    seen = helping.get(url).json()
    assert (seen["status"], seen["is_mine"], seen["can_handle"]) == ("open", False, True)
    assert seen["messages"][0]["body"] == FORM["description"]  # kept as typed, as plain text
    assert seen["related_page"] == "/dashboard"
    assert act(helping, url, "start") == 200
    assert helping.post(f"{url}/messages", json={"message": "Two jobs are on hold."}).is_success
    assert asking.post(f"{url}/messages", json={"message": "Thank you."}).is_success
    assert act(helping, url, "resolve") == 200
    mine = asking.get(url).json()
    assert (mine["status"], mine["assigned_to"], mine["can_handle"]) == (
        "resolved", "Test User", False,
    )  # fmt: skip
    assert [message["body"] for message in mine["messages"]][1:] == [
        "Two jobs are on hold.",
        "Thank you.",
    ]
    assert asking.post(f"{url}/reopen", json={"message": "  "}).status_code == 422
    reopened = asking.post(f"{url}/reopen", json={"message": "It is back."}).json()
    assert (reopened["status"], reopened["resolved_at"]) == ("open", None)
    assert reopened["messages"][-1]["body"] == "It is back."

    events = db.scalars(select(AuditEvent).where(AuditEvent.target_type == "support_request"))
    kept = [f"{event.action} {event.target_label} {event.details}" for event in events]
    assert len(kept) == 6 and not any("low" in line or "back" in line for line in kept)


@pytest.mark.parametrize("path", [[], ["start"], ["start", "resolve"]])
def test_every_move_from_every_status(
    db: Session, asking: TestClient, helping: TestClient, path: list[str]
) -> None:
    url = create(asking)
    for action in path:
        assert act(helping, url, action) == 200
    allowed = [{"start", "messages"}, {"resolve", "messages"}, {"reopen"}][len(path)]
    for action in {"start", "resolve", "reopen", "messages"} - allowed:
        assert act(helping, url, action) == 409
    assert (
        db.scalar(select(SupportRequest.status)) == ["open", "in_progress", "resolved"][len(path)]
    )


def test_for_anyone_else_the_request_does_not_exist(
    client: TestClient, make_account, asking: TestClient
) -> None:
    url = create(asking)
    reviewer = device(client, make_account("reviewer"))
    assert reviewer.get(URL).json() == {"sees_all": False, "requests": []}
    assert reviewer.get(url).status_code == 404
    assert act(reviewer, url, "messages") == act(reviewer, url, "reopen") == 404
    assert act(reviewer, url, "start") == act(asking, url, "start") == 403


def test_everyone_on_a_shared_account_sees_its_requests(client: TestClient, make_account) -> None:
    shared: Account = make_account("shared", is_shared=True)
    url = create(device(client, shared))
    assert device(client, shared).get(url).json()["is_mine"]


@pytest.mark.parametrize(
    "changes",
    [
        {"category": "sales"},
        {"subject": " "},
        {"subject": "x" * 121},
        {"description": ""},
        {"description": "x" * 2001},
        {"related_page": "https://example.com"},
        {"related_page": "/dashboard?salesperson=Someone"},
    ],
)
def test_refused_forms(asking: TestClient, changes: dict) -> None:
    assert asking.post(URL, json=FORM | changes).status_code == 422


def test_the_help_center_explains_every_rule_in_the_words_of_the_code() -> None:
    path = Path(__file__).parents[2] / "frontend/src/features/help/rules.json"
    shown = json.loads(path.read_text())
    assert shown == [
        {"code": code, "title": rule.title, "action": rule.action, "why": rule.why}
        for code, rule in RULES.items()
    ]
