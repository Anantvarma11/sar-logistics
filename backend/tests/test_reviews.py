"""Access reviews, from the first copy to the finished report."""

import csv
import io
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import cli
from app.core.clock import utc_now
from app.models import (
    AccessReview,
    AuditEvent,
    Project,
    ProjectAccess,
    Role,
    RolePermission,
    Team,
    TeamMember,
    User,
    UserRole,
)
from app.org.projects import REVIEW_PROJECT_ID, can_open
from tests.conftest import Account
from tests.test_access_rules import held, role_id
from tests.test_requests import device

URL = "/api/access/reviews"
PROJECT = "Sales and Operations Review"


@pytest.fixture
def admin(make_account) -> Account:
    return make_account("admin", role="administrator")


@pytest.fixture
def seller(make_account) -> Account:
    return make_account("seller", role="salesperson")


@pytest.fixture
def office(client: TestClient, admin: Account) -> TestClient:
    return device(client, admin)


def start(client: TestClient, scope: str = "everyone", target: uuid.UUID | None = None) -> dict:
    form = {"name": "Year end", "scope": scope, "target_id": str(target) if target else ""}
    response = client.post(URL, json=form)
    assert response.status_code == 201, response.text
    return response.json()


def line(review: dict, username: str, target: str) -> dict:
    [found] = [
        item
        for item in review["lines"]
        if (item["username"], item["target_name"]) == (username, target)
    ]
    return found


def decide(client: TestClient, review: dict, item: dict, decision: str, note: str = "") -> dict:
    form = {"decision": decision, "note": note}
    response = client.put(f"{URL}/{review['id']}/items/{item['id']}", json=form)
    assert response.status_code == 200, response.text
    return response.json()


def keep_the_rest(client: TestClient, review: dict) -> dict:
    for item in review["lines"]:
        if item["decision"] is None and not item["is_mine"]:
            review = decide(client, review, item, "keep")
    return review


def finish(client: TestClient, review: dict) -> dict:
    """Looks at the list first, as the page does, and agrees to exactly that."""
    outcomes = client.post(f"{URL}/{review['id']}/preview").json()
    removals = [o["item_id"] for o in outcomes if o["result"] == "removed"]
    response = client.post(f"{URL}/{review['id']}/complete", json={"removals": removals})
    assert response.status_code == 200, response.text
    return response.json()


def test_a_full_review(
    db: Session, client: TestClient, admin: Account, seller: Account, office: TestClient
) -> None:
    review = start(office)
    assert {(i["username"], i["kind"], i["target_name"]) for i in review["lines"]} == {
        ("admin", "role", "Administrator"),
        ("admin", "project", PROJECT),
        ("seller", "role", "Salesperson"),
        ("seller", "project", PROJECT),
    }
    assert line(review, "seller", "Salesperson")["last_sign_in_at"] is None
    assert line(review, "admin", "Administrator")["last_sign_in_at"] is not None
    assert (review["decided"], review["can_complete"]) == (0, False)

    review = decide(office, review, line(review, "seller", "Salesperson"), "remove", "Left sales")
    assert not review["can_complete"]
    early = office.post(f"{URL}/{review['id']}/complete", json={"removals": []})
    assert early.json()["error"]["code"] == "undecided"
    review = decide(office, review, line(review, "seller", PROJECT), "keep")
    assert (review["decided"], review["can_complete"]) == (2, True)  # the admin's own two are left

    outcomes = office.post(f"{URL}/{review['id']}/preview").json()
    assert {(o["target_name"], o["result"]) for o in outcomes} == {
        (PROJECT, None),  # the admin's own two, which nobody reviewed
        ("Administrator", None),
        ("Salesperson", "removed"),
    }
    assert held(db, seller) == {"salesperson"}  # looking changes nothing
    assert db.scalar(select(AuditEvent).where(AuditEvent.action == "user.roles_changed")) is None

    review = finish(office, review)
    db.expire_all()
    assert held(db, seller) == set()
    assert can_open(db, seller.user.id, REVIEW_PROJECT_ID)
    assert (review["status"], review["can_change"]) == ("completed", False)
    results = {(i["username"], i["target_name"]): i["result"] for i in review["lines"]}
    assert results == {
        ("admin", "Administrator"): None,
        ("admin", PROJECT): None,
        ("seller", "Salesperson"): "removed",
        ("seller", PROJECT): "kept",
    }
    event = db.scalar(select(AuditEvent).where(AuditEvent.action == "review.completed"))
    assert event.details == {"removed": 1, "kept": 1, "not_reviewed": 2}

    # A finished review never changes again.
    item = line(review, "seller", PROJECT)
    again = office.put(f"{URL}/{review['id']}/items/{item['id']}", json={"decision": "keep"})
    assert again.status_code == 409
    for action in ("preview", "complete", "cancel"):
        response = office.post(f"{URL}/{review['id']}/{action}", json={"removals": []})
        assert response.json()["error"]["code"] == "review_closed", action


def test_nobody_reviews_themselves_but_another_reviewer_can(
    db: Session, client: TestClient, make_account, admin: Account, office: TestClient
) -> None:
    other = make_account("second", role="administrator")
    review = start(office, "role", role_id(db, "administrator"))
    mine = line(review, "admin", "Administrator")
    assert mine["is_mine"]
    path = f"{URL}/{review['id']}/items/{mine['id']}"
    refused = office.put(path, json={"decision": "keep"})
    assert refused.json()["error"]["code"] == "access_rule"

    helper = device(client, other)
    seen = helper.get(f"{URL}/{review['id']}").json()
    assert not line(seen, "admin", "Administrator")["is_mine"]
    decide(helper, seen, mine, "remove", "Works in another team now")
    review = decide(office, review, line(review, "second", "Administrator"), "keep")
    # The person it is about can't carry it out. Someone else can.
    [outcome] = office.post(f"{URL}/{review['id']}/preview").json()
    assert outcome["result"] == "blocked"
    review = finish(helper, helper.get(f"{URL}/{review['id']}").json())
    assert line(review, "admin", "Administrator")["result"] == "removed"
    assert held(db, admin) == set()


def test_blocked_and_already_removed_lines(
    db: Session, client: TestClient, make_account, admin: Account, seller: Account, office
) -> None:
    """A role taken away in the meantime, and a project that comes from a team."""
    team = Team(name="Sea freight", created_at=utc_now())
    db.add(team)
    db.flush()
    member = make_account("member", role="analyst", project=False)
    both = make_account("both", role="analyst")
    for account in (member, both):
        db.add(TeamMember(team_id=team.id, user_id=account.user.id, added_at=utc_now()))
    db.add(ProjectAccess(project_id=REVIEW_PROJECT_ID, team_id=team.id, granted_at=utc_now()))
    db.commit()

    review = start(office)
    assert line(review, "member", PROJECT)["through_teams"] == "Sea freight"
    for username, target in (
        ("member", PROJECT),
        ("both", PROJECT),
        ("seller", "Salesperson"),
        ("member", "Analyst"),
    ):
        review = decide(office, review, line(review, username, target), "remove", "Not needed")
    review = keep_the_rest(office, review)
    office.put(f"/api/access/users/{seller.user.id}/roles", json={"role_ids": []})

    review = finish(office, review)
    found = {
        (i["username"], i["target_name"]): (i["result"], i["result_reason"])
        for i in review["lines"]
    }
    assert found["seller", "Salesperson"] == ("already_gone", None)
    assert found["member", PROJECT] == (
        "blocked",
        "This comes from a team (Sea freight). Change it under Teams.",
    )
    assert found["both", PROJECT] == (
        "removed",
        "They can still open it through a team (Sea freight).",
    )
    assert found["member", "Analyst"] == ("removed", None)  # one refusal doesn't stop the rest
    db.expire_all()
    assert can_open(db, member.user.id, REVIEW_PROJECT_ID)


def test_a_reviewer_without_users_manage_cannot_remove_roles(
    db: Session, client: TestClient, make_account, seller: Account
) -> None:
    role = Role(
        key="checker", name="Checker", description="Checks", is_system=False, created_at=utc_now()
    )
    db.add(role)
    db.flush()
    db.add(RolePermission(role_id=role.id, permission_key="reviews.manage"))
    checker = make_account("checker", role="analyst")
    db.add(UserRole(user_id=checker.user.id, role_id=role.id, granted_at=utc_now()))
    db.commit()
    browser = device(client, checker)
    review = start(browser, "role", role_id(db, "salesperson"))
    review = decide(browser, review, review["lines"][0], "remove", "Not needed")
    review = finish(browser, review)
    [item] = review["lines"]
    assert item["result"] == "blocked"
    assert "Add and change users" in item["result_reason"]
    assert held(db, seller) == {"salesperson"}


def test_nothing_happens_when_the_list_changed_after_it_was_shown(
    db: Session, seller: Account, office: TestClient
) -> None:
    review = start(office, "role", role_id(db, "salesperson"))
    decide(office, review, review["lines"][0], "remove", "Not needed")
    response = office.post(f"{URL}/{review['id']}/complete", json={"removals": []})
    assert response.json()["error"]["code"] == "review_changed"
    assert held(db, seller) == {"salesperson"}
    assert db.scalar(select(AccessReview.status)) == "open"


def test_scopes_and_refused_forms(
    db: Session, make_account, seller: Account, office: TestClient
) -> None:
    make_account("gone", role="salesperson", is_active=False)
    by_role = start(office, "role", role_id(db, "salesperson"))
    assert [i["username"] for i in by_role["lines"]] == ["seller"]  # the active one only
    assert by_role["scope_name"] == "Salesperson"
    by_project = start(office, "project", REVIEW_PROJECT_ID)
    assert {i["kind"] for i in by_project["lines"]} == {"project"}

    bad_forms = [
        {"name": "", "scope": "everyone"},
        {"name": "No target", "scope": "role"},
        {"name": "Odd", "scope": "everyone", "target_id": str(REVIEW_PROJECT_ID)},
        {"name": "Unknown", "scope": "project", "target_id": str(uuid.uuid4())},
        {"name": "Empty", "scope": "role", "target_id": str(role_id(db, "manager"))},
    ]
    assert [office.post(URL, json=form).status_code for form in bad_forms] == [422] * 5
    path = f"{URL}/{by_role['id']}/items/{by_role['lines'][0]['id']}"
    assert office.put(path, json={"decision": "remove", "note": " "}).status_code == 422
    other = f"{URL}/{by_project['id']}/items/{by_role['lines'][0]['id']}"
    assert office.put(other, json={"decision": "keep"}).status_code == 404

    assert office.post(f"{URL}/{by_role['id']}/cancel").status_code == 204
    statuses = {r["name"]: r["status"] for r in office.get(URL).json()["reviews"]}
    assert set(statuses.values()) <= {"open", "cancelled"}
    assert office.get(f"{URL}/{by_role['id']}/report.csv").status_code == 409


def test_the_report_cannot_run_formulas(
    db: Session, client: TestClient, make_account, seller: Account, office: TestClient
) -> None:
    review = start(office, "role", role_id(db, "salesperson"))
    decide(office, review, review["lines"][0], "remove", "=1+1")
    finish(office, review)
    reviewer = device(client, make_account("viewer"))  # may read it, and change nothing
    response = reviewer.get(f"{URL}/{review['id']}/report.csv")
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    [headings, row] = csv.reader(io.StringIO(response.content.decode("utf-8-sig")))
    found = dict(zip(headings, row, strict=True))
    assert (found["Username"], found["Note"], found["Result"]) == ("seller", "'=1+1", "Removed")
    assert found["Last sign-in (UTC)"] == "Never"


def test_a_sample_user_in_a_review_is_deactivated_and_not_deleted(
    db: Session, office: TestClient, capsys: pytest.CaptureFixture
) -> None:
    assert cli.main(["seed-sample-org"]) == 0
    start(office, "role", role_id(db, "analyst"))  # two of the four sample people
    assert cli.main(["remove-sample-org"]) == 0
    assert "2 users are in an access review, so they stay." in capsys.readouterr().out
    db.expire_all()
    left = db.scalars(select(User).where(User.is_sample)).all()
    assert [user.is_active for user in left] == [False, False]
    assert cli.main(["remove-sample-org"]) == 0
    assert "There are no sample records." in capsys.readouterr().out
    assert cli.main(["seed-sample-org"]) == 0  # the same two come back into use
    db.expire_all()
    assert db.scalars(select(User.is_active).where(User.is_sample)).all() == [True] * 4
    assert db.get(Project, REVIEW_PROJECT_ID)
