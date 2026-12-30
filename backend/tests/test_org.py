"""Who can open a dataset, and the organization, team and project settings."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import cli
from app.core.clock import utc_now
from app.models import (
    AccessRequest,
    AuditEvent,
    Base,
    BusinessUnit,
    Project,
    ProjectAccess,
    Team,
    TeamMember,
    User,
)
from app.org.projects import REVIEW_PROJECT_ID
from tests.conftest import Account
from tests.test_data_hub import upload
from tests.test_login import try_login
from tests.test_pipeline import WORKBOOK, load
from tests.test_requests import REASON, device

# Every route that returns something from one dataset.
DATASET_ROUTES = [
    "/api/batches/{id}",
    "/api/batches/{id}/quality",
    "/api/batches/{id}/records",
    "/api/batches/{id}/corrections",
    "/api/batches/{id}/corrections.csv",
    "/api/dashboard?batch_id={id}",
    "/api/dashboard?batch_id={id}&month=2025-08",
    "/api/shipments?batch_id={id}",
    "/api/shipments?batch_id={id}&exception=negative_margin",
]


@pytest.fixture
def admin(client: TestClient, make_account) -> TestClient:
    return device(client, make_account("admin", role="administrator"))


def make_team(db: Session, *members: Account, opens: bool = True, **details) -> Team:
    team = Team(name=f"Team {uuid.uuid4()}", created_at=utc_now(), **details)
    db.add(team)
    db.flush()
    db.add_all(TeamMember(team_id=team.id, user_id=m.user.id, added_at=utc_now()) for m in members)
    if opens:
        db.add(ProjectAccess(project_id=REVIEW_PROJECT_ID, team_id=team.id, granted_at=utc_now()))
    db.commit()
    return team


def check_access(client: TestClient, batch_id: uuid.UUID, can_open: bool) -> None:
    """The dataset is either on every page or on none of them."""
    wanted = 200 if can_open else 404
    found = {url: client.get(url.format(id=batch_id)).status_code for url in DATASET_ROUTES}
    assert found == dict.fromkeys(DATASET_ROUTES, wanted)
    listed = [batch["id"] for batch in client.get("/api/batches").json()["batches"]]
    assert listed == ([str(batch_id)] if can_open else [])
    default = client.get("/api/auth/me").json()["default_batch_id"]
    assert default == (str(batch_id) if can_open else None)
    home = client.get("/api/home").json()
    for section in ("dataset", "kpis", "overview"):
        assert home[section]["status"] == ("ready" if can_open else "empty")
    assert [batch["id"] for batch in home["activity"]["data"]] == listed
    if not can_open:
        assert home["attention"]["data"]["items"] == []


def test_dataset_access_directly_and_through_a_team(
    client: TestClient, db: Session, make_account
) -> None:
    batch_id = load(db, WORKBOOK).batch.id
    direct = make_account("direct")
    check_access(device(client, direct), batch_id, True)

    account = make_account("person", project=False)
    person = device(client, account)
    check_access(person, batch_id, False)
    team = make_team(db, account)
    check_access(person, batch_id, True)
    team.is_active = False
    db.commit()
    check_access(person, batch_id, False)
    team.is_active = True
    db.query(TeamMember).delete()
    db.commit()
    check_access(person, batch_id, False)


def test_removed_access_and_a_deactivated_project(
    client: TestClient, db: Session, make_account, admin: TestClient
) -> None:
    batch_id = load(db, WORKBOOK).batch.id
    person = device(client, make_account("person"))
    [project] = admin.get("/api/projects").json()["projects"]
    url = f"/api/projects/{project['id']}"
    mine = next(access for access in project["access"] if access["detail"] == "person")
    assert admin.delete(f"{url}/access/{mine['id']}").status_code == 200
    check_access(person, batch_id, False)
    assert admin.delete(f"{url}/access/{mine['id']}").status_code == 404

    user_id = str(db.scalar(select(User.id).where(User.username == "person")))
    for _ in range(2):  # giving it twice changes nothing
        assert admin.post(f"{url}/access", json={"user_id": user_id}).status_code == 200
    check_access(person, batch_id, True)
    form = {"name": project["name"], "is_active": False}
    assert admin.put(url, json=form).status_code == 200
    check_access(person, batch_id, False)
    check_access(admin, batch_id, False)  # an administrator has no way around the rule
    assert admin.put(url, json=form | {"is_active": True}).status_code == 200
    check_access(person, batch_id, True)


def test_a_personal_upload_never_joins_a_project(
    client: TestClient, db: Session, make_account, admin: TestClient
) -> None:
    owner = device(client, make_account("owner", project=False))
    own = upload(owner).json()["batch"]["id"]
    assert owner.get(f"/api/batches/{own}/quality").status_code == 200
    assert owner.get("/api/auth/me").json()["default_batch_id"] is None
    assert admin.get(f"/api/batches/{own}").status_code == 404
    url = f"/api/projects/{REVIEW_PROJECT_ID}/datasets/{own}"
    assert admin.put(url).status_code == 404


def test_a_dataset_moves_to_another_project_and_access_follows(
    client: TestClient, db: Session, make_account, admin: TestClient
) -> None:
    batch_id = load(db, WORKBOOK).batch.id
    person = device(client, make_account("person"))
    projects = admin.post("/api/projects", json={"name": "Second"}).json()["projects"]
    second = projects[-1]
    assert not second["can_open"] and second["access"] == []
    moved = admin.put(f"/api/projects/{second['id']}/datasets/{batch_id}").json()["projects"]
    assert [project["dataset_count"] for project in moved] == [0, 1]
    assert moved[1]["datasets"] == []  # its file name is hidden from people who can't open it
    check_access(person, batch_id, False)
    same = {"name": "second"}
    assert admin.post("/api/projects", json=same).status_code == 409


def test_asking_for_a_project(
    client: TestClient, db: Session, make_account, admin: TestClient
) -> None:
    batch_id = load(db, WORKBOOK).batch.id
    person = device(client, make_account("person", project=False))
    manager = device(client, make_account("manager", role="manager", project=False))
    [option] = person.get("/api/access/requests/options").json()["projects"]
    assert option["blocked_because"] is None
    form = {"project_id": option["id"], "reason": REASON}
    sent = person.post("/api/access/requests", json=form)
    url = f"/api/access/requests/{sent.json()['requests'][0]['id']}"
    assert person.post("/api/access/requests", json=form).status_code == 409
    both = form | {"role_id": str(uuid.uuid4())}
    assert person.post("/api/access/requests", json=both).status_code == 422

    assert manager.post(f"{url}/start").status_code == 204
    refused = manager.post(f"{url}/approve", json={})
    assert "You can't open this project yourself" in refused.text
    check_access(person, batch_id, False)
    assert admin.post(f"{url}/approve", json={}).status_code == 204
    check_access(person, batch_id, True)
    [option] = person.get("/api/access/requests/options").json()["projects"]
    assert option["blocked_because"] == "You can already open this project."


def test_the_organization_profile(client: TestClient, db: Session, make_account, admin) -> None:
    profile = admin.get("/api/org/profile").json()
    assert profile["display_name"] == "SAR Group" and profile["updated_by"] is None
    assert [value for value in profile.values() if value][1:] == [profile["updated_at"]]
    form = {"display_name": "SAR Group", "industry": "Logistics", "contact_email": "a@example.com"}
    saved = admin.put("/api/org/profile", json=form).json()
    assert (saved["industry"], saved["updated_by"]) == ("Logistics", "Test User")
    for wrong in ({"website": "example"}, {"contact_email": "x"}, {"display_name": " "}):
        assert admin.put("/api/org/profile", json=form | wrong).status_code == 422
    event = db.scalar(select(AuditEvent).where(AuditEvent.action == "organization.updated"))
    assert event.details == {"changed": ["contact_email", "industry"]}
    reviewer = device(client, make_account("reviewer"))
    assert reviewer.get("/api/org/profile").json()["industry"] == "Logistics"


def test_business_units(db: Session, make_account, admin: TestClient) -> None:
    [unit] = admin.post("/api/org/units", json={"name": "Export", "code": "EX"}).json()
    assert (unit["teams"], unit["users"]) == (0, 0)
    assert admin.post("/api/org/units", json={"name": "EXPORT"}).status_code == 409
    assert admin.post("/api/org/units", json={"name": "Other", "code": "ex"}).status_code == 409
    team = {"name": "Desk", "business_unit_id": unit["id"]}
    assert admin.post("/api/org/teams", json=team).status_code == 201
    person = make_account("person")
    details = {"display_name": "Person", "business_unit_id": unit["id"]}
    url = f"/api/access/users/{person.user.id}"
    assert admin.patch(url, json=details).json()["business_unit"]["name"] == "Export"
    form = {"name": "Export", "code": "EX", "is_active": False}
    [unit] = admin.put(f"/api/org/units/{unit['id']}", json=form).json()
    assert (unit["teams"], unit["users"], unit["is_active"]) == (1, 1, False)
    other = make_account("other")
    url = f"/api/access/users/{other.user.id}"
    assert admin.patch(url, json=details).status_code == 422  # no longer active


def test_what_a_team_owner_can_do(
    client: TestClient, db: Session, make_account, admin: TestClient
) -> None:
    owner = make_account("owner", role="salesperson")
    person = make_account("person", project=False)
    team = make_team(db, owner_user_id=owner.user.id)
    url = f"/api/org/teams/{team.id}"
    here = device(client, owner)
    detail = here.get(url).json()
    assert detail["can_change_members"] and detail["projects"] == ["Sales and Operations Review"]
    gains = {c["username"]: c["gains"] for c in detail["candidates"]}
    assert gains["person"] == detail["projects"] and gains["admin"] == []
    assert "owner" not in gains

    member = {"user_id": str(person.user.id)}
    added = here.post(f"{url}/members", json=member).json()
    assert [p["username"] for p in added["people"]] == ["person"]
    assert here.post(f"{url}/members", json={"user_id": str(owner.user.id)}).status_code == 403
    assert here.put(url, json={"name": "Mine"}).status_code == 403
    outsider = device(client, make_account("outsider"))
    for response in (
        outsider.post(f"{url}/members", json=member),
        outsider.delete(f"{url}/members/{person.user.id}"),
    ):
        assert response.json()["error"]["code"] == "forbidden"
    assert here.delete(f"{url}/members/{person.user.id}").json()["people"] == []

    # The owner loses the project, and with it the right to hand it out.
    db.query(ProjectAccess).filter_by(user_id=owner.user.id).delete()
    db.commit()
    refused = here.post(f"{url}/members", json=member)
    assert "opens a project that you can't open yourself" in refused.text
    assert admin.post(f"{url}/members", json=member).status_code == 200
    assert admin.put(url, json={"name": "Closed", "is_active": False}).json()["projects"] == []
    again = {"user_id": str(owner.user.id)}
    assert admin.post(f"{url}/members", json=again).json()["error"]["code"] == "team_inactive"


def counts(db: Session) -> dict[str, int]:
    db.expire_all()
    # The history only grows, and the test itself tries to sign in.
    left_out = {"audit_events", "login_attempts"}
    names = [t.name for t in Base.metadata.sorted_tables if t.name not in left_out]
    return {name: db.scalar(text(f"SELECT count(*) FROM {name}")) for name in names}


def test_sample_records_come_and_go_without_touching_real_ones(
    client: TestClient, db: Session, make_account, admin: TestClient, capsys
) -> None:
    load(db, WORKBOOK)
    real = make_account("real")
    make_team(db, real)
    before = counts(db)
    assert cli.main(["seed-sample-org"]) == 0
    assert cli.main(["seed-sample-org"]) == 1
    after = counts(db)
    added = {name: after[name] - before[name] for name in after if after[name] != before[name]}
    assert added == {
        "users": 4, "user_roles": 4, "business_units": 2, "teams": 2, "team_members": 4,
        "access_requests": 2,
    }  # fmt: skip
    for model in (User, Team, BusinessUnit):
        label = User.display_name if model is User else model.name
        names = db.scalars(select(label).where(model.is_sample)).all()
        assert all(name.startswith("Sample ") for name in names)
    statuses = db.scalars(select(AccessRequest.status)).all()
    assert statuses == ["pending", "pending"]
    assert db.scalars(select(User.last_sign_in_at).where(User.is_sample)).all() == [None] * 4
    asha = db.scalar(select(User).where(User.username == "sample.asha"))
    assert try_login(client, "sample.asha", "any password").status_code == 401

    # Real records now point at sample ones, and a sample person gets project access.
    real.user.business_unit_id = asha.business_unit_id
    team = db.scalar(select(Team).where(~Team.is_sample))
    team.owner_user_id = asha.id
    db.add(TeamMember(team_id=team.id, user_id=asha.id, added_at=utc_now()))
    db.commit()
    for request in admin.get("/api/access/requests").json()["requests"]:
        url = f"/api/access/requests/{request['id']}"
        assert admin.post(f"{url}/start").status_code == 204
        assert admin.post(f"{url}/approve", json={}).status_code == 204
    events = db.scalar(select(func.count()).select_from(AuditEvent))
    assert cli.main(["remove-sample-org"]) == 0
    assert counts(db) == before
    assert db.scalar(select(func.count()).select_from(AuditEvent)) == events + 1
    assert db.get(User, real.user.id).business_unit_id is None
    assert cli.main(["remove-sample-org"]) == 0
    assert "There are no sample records." in capsys.readouterr().out


def test_an_account_made_on_the_command_line_can_open_the_shared_dataset(
    client: TestClient, db: Session, capsys
) -> None:
    db.get(Project, REVIEW_PROJECT_ID).name = "Renamed"
    db.commit()
    assert cli.main(["import-file", str(WORKBOOK)]) == 0
    assert cli.main(["create-user", "--username", "new", "--shared", "--generate-password"]) == 0
    output = capsys.readouterr().out
    assert "They can open the project Renamed." in output
    password = output.split("Password, shown only this once: ")[1].split()[0]
    assert try_login(client, "new", password).json()["default_batch_id"] is not None
