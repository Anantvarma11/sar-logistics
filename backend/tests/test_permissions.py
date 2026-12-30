"""Every route called as every role and as a signed-out visitor.

Both tables below are written out by hand from the specification. They are not read from the app, so
a wrong permission in the code can't also be the expected answer.
"""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access.checks import Access
from app.access.permissions import BUILT_IN_ROLES, PERMISSIONS
from app.main import app, create_app
from app.models import Role, RolePermission
from tests.test_access import PUBLIC, api_endpoints

VIEWS = {"data.view", "data.upload", "dashboard.view", "crm.view", "crm.edit", "org.view"}
ROLES = {
    "administrator": VIEWS
    | {
        "org.manage", "access.view", "users.manage", "roles.manage", "projects.manage",
        "requests.decide", "reviews.manage", "security.manage", "support.manage",
    },
    "manager": VIEWS | {"access.view", "requests.decide"},
    "analyst": {"data.view", "data.upload", "dashboard.view", "org.view"},
    "salesperson": {"dashboard.view", "crm.view", "crm.edit", "org.view"},
    "reviewer": VIEWS | {"access.view"},
}  # fmt: skip

EVERYONE: set[str] = set()
# Any one of the permissions is enough. EVERYONE means anyone who is signed in, for themselves.
ROUTES = {
    "GET /api/auth/me": EVERYONE,
    "POST /api/auth/logout": EVERYONE,
    "POST /api/auth/password": EVERYONE,
    "GET /api/home": EVERYONE,
    "GET /api/batches": {"data.view", "dashboard.view"},
    "GET /api/batches/{batch_id}": {"data.view", "dashboard.view"},
    "GET /api/batches/{batch_id}/quality": {"data.view"},
    "GET /api/batches/{batch_id}/records": {"data.view"},
    "GET /api/batches/{batch_id}/corrections": {"data.view"},
    "GET /api/batches/{batch_id}/corrections.csv": {"data.view"},
    "POST /api/batches/preview": {"data.upload"},
    "POST /api/batches": {"data.upload"},
    "GET /api/dashboard": {"dashboard.view"},
    "GET /api/shipments": {"dashboard.view"},
    "GET /api/enquiries": {"crm.view"},
    "GET /api/enquiries/{enquiry_id}": {"crm.view"},
    "POST /api/enquiries": {"crm.edit"},
    "POST /api/enquiries/samples": {"crm.edit"},
    "PATCH /api/enquiries/{enquiry_id}": {"crm.edit"},
    "POST /api/enquiries/{enquiry_id}/stage": {"crm.edit"},
    "GET /api/access/users": {"access.view"},
    "GET /api/access/users/{user_id}": {"access.view"},
    "POST /api/access/users": {"users.manage"},
    "PATCH /api/access/users/{user_id}": {"users.manage"},
    "PUT /api/access/users/{user_id}/roles": {"users.manage"},
    "POST /api/access/users/{user_id}/password": {"users.manage"},
    "POST /api/access/users/{user_id}/sign-out": {"users.manage"},
    "POST /api/access/users/{user_id}/deactivate": {"users.manage"},
    "POST /api/access/users/{user_id}/reactivate": {"users.manage"},
    "GET /api/access/roles": {"access.view"},
    "GET /api/access/requests": EVERYONE,
    "GET /api/access/requests/options": EVERYONE,
    "POST /api/access/requests": EVERYONE,
    "POST /api/access/requests/{request_id}/start": {"requests.decide"},
    "POST /api/access/requests/{request_id}/approve": {"requests.decide"},
    "POST /api/access/requests/{request_id}/reject": {"requests.decide"},
    "GET /api/access/reviews": {"access.view", "reviews.manage"},
    "POST /api/access/reviews": {"reviews.manage"},
    "GET /api/access/reviews/{review_id}": {"access.view", "reviews.manage"},
    "PUT /api/access/reviews/{review_id}/items/{item_id}": {"reviews.manage"},
    "POST /api/access/reviews/{review_id}/preview": {"reviews.manage"},
    "POST /api/access/reviews/{review_id}/complete": {"reviews.manage"},
    "POST /api/access/reviews/{review_id}/cancel": {"reviews.manage"},
    "GET /api/access/reviews/{review_id}/report.csv": {"access.view", "reviews.manage"},
    "GET /api/security/sign-in": {"access.view"},
    "GET /api/security/settings": {"access.view", "security.manage"},
    "PUT /api/security/limits": {"security.manage"},
    "PUT /api/security/sso-draft": {"security.manage"},
    "GET /api/security/history": {"access.view"},
    "GET /api/notices": EVERYONE,
    "GET /api/notices/unread": EVERYONE,
    "POST /api/notices/read": EVERYONE,
    "PUT /api/notices/switches/{kind}": EVERYONE,
    "GET /api/org/profile": {"org.view"},
    "PUT /api/org/profile": {"org.manage"},
    "GET /api/org/units": {"org.view"},
    "POST /api/org/units": {"org.manage"},
    "PUT /api/org/units/{unit_id}": {"org.manage"},
    "GET /api/org/teams": {"org.view"},
    "POST /api/org/teams": {"org.manage"},
    "GET /api/org/teams/{team_id}": {"org.view"},
    "PUT /api/org/teams/{team_id}": {"org.manage"},
    # A team's owner can change its members without org.manage. test_org.py covers that.
    "POST /api/org/teams/{team_id}/members": {"org.view"},
    "DELETE /api/org/teams/{team_id}/members/{user_id}": {"org.view"},
    "GET /api/projects": {"access.view", "projects.manage"},
    "POST /api/projects": {"projects.manage"},
    "PUT /api/projects/{project_id}": {"projects.manage"},
    "POST /api/projects/{project_id}/access": {"projects.manage"},
    "DELETE /api/projects/{project_id}/access/{access_id}": {"projects.manage"},
    "PUT /api/projects/{project_id}/datasets/{batch_id}": {"projects.manage"},
    "GET /api/support": EVERYONE,
    "POST /api/support": EVERYONE,
    "GET /api/support/{request_id}": EVERYONE,
    "POST /api/support/{request_id}/messages": EVERYONE,
    "POST /api/support/{request_id}/start": {"support.manage"},
    "POST /api/support/{request_id}/resolve": {"support.manage"},
    "POST /api/support/{request_id}/reopen": EVERYONE,
    "GET /api/profile": EVERYONE,
    "PATCH /api/profile": EVERYONE,
    "POST /api/profile/sign-out-others": EVERYONE,
    "GET /api/profile/activity": EVERYONE,
    "POST /api/access/roles": {"roles.manage"},
    "POST /api/access/roles/{role_id}/preview": {"roles.manage"},
    "PUT /api/access/roles/{role_id}": {"roles.manage"},
    "DELETE /api/access/roles/{role_id}": {"roles.manage"},
}
BEFORE_PASSWORD_CHANGE = {
    "GET /api/auth/me", "POST /api/auth/logout", "POST /api/auth/password",
}  # fmt: skip


def call(client: TestClient, route: str):
    method, path = route.split(" ")
    url = "/".join(str(uuid.uuid4()) if part.startswith("{") else part for part in path.split("/"))
    return client.request(method, url)


def error_code(response) -> str | None:
    return response.json()["error"]["code"] if response.status_code >= 400 else None


def undeclared(target: FastAPI) -> list[str]:
    """Private routes that don't say who may use them, or say it twice."""
    found = []
    for route in iter_route_contexts(target.routes):
        if not (route.path or "").startswith("/api"):
            continue
        for method in route.methods or ():
            declared = [d for d in route.dependant.dependencies if isinstance(d.call, Access)]
            if (method, route.path) not in PUBLIC and len(declared) != 1:
                found.append(f"{method} {route.path}")
    return found


def test_the_built_in_roles_are_the_specified_ones(db: Session) -> None:
    assert {key: set(role.permissions) for key, role in BUILT_IN_ROLES.items()} == ROLES
    assert set(PERMISSIONS) == ROLES["administrator"]
    stored: dict[str, set[str]] = {}
    for role, permission in db.execute(
        select(Role, RolePermission.permission_key).join_from(Role, RolePermission)
    ):
        assert role.is_system
        assert role.name == BUILT_IN_ROLES[role.key].name
        assert role.description == BUILT_IN_ROLES[role.key].description
        stored.setdefault(role.key, set()).add(permission)
    assert stored == ROLES


def test_every_route_declares_who_may_use_it() -> None:
    assert undeclared(app) == []
    private = {f"{method} {path}" for method, path in api_endpoints(app) - PUBLIC}
    assert private == set(ROUTES), "Add a new route to ROUTES above."


def test_that_check_notices_a_route_without_a_declaration() -> None:
    changed = create_app()

    @changed.get("/api/forgotten")
    def forgotten() -> None: ...

    assert undeclared(changed) == ["GET /api/forgotten"]


def test_every_route_as_a_signed_out_visitor(client: TestClient) -> None:
    assert {route: call(client, route).status_code for route in ROUTES} == dict.fromkeys(
        ROUTES, 401
    )


@pytest.mark.parametrize("role", ROLES)
def test_every_route_as_every_role(client: TestClient, make_account, role: str) -> None:
    account = make_account(role, role=role)
    wrong = []
    for route, needed in ROUTES.items():
        account.sign_in(client)  # signing out is one of the routes
        response = call(client, route)
        allowed = not needed or bool(needed & ROLES[role])
        # The IDs are made up and the bodies are empty, so an allowed call may still get 404 or 422.
        if allowed != (error_code(response) != "forbidden") or response.status_code in (401, 500):
            wrong.append((route, response.status_code))
        if not allowed:
            assert response.status_code == 403
            named = response.json()["error"]["details"]["permission"]
            assert PERMISSIONS[named].label in response.json()["error"]["message"]
    assert wrong == []


def test_only_three_routes_work_before_a_temporary_password_is_changed(
    client: TestClient, make_account
) -> None:
    account = make_account(role="administrator", must_change_password=True)
    for route in ROUTES:
        account.sign_in(client)
        blocked = error_code(call(client, route)) == "password_change_required"
        assert blocked == (route not in BEFORE_PASSWORD_CHANGE), route


@pytest.mark.parametrize(
    ("role", "sections", "kinds"),
    [
        (
            "analyst",
            {"dataset", "kpis", "attention", "overview", "activity"},
            {"negative_margin", "no_salesperson", "no_customer", "question", "corrections"},
        ),
        (
            "salesperson",
            {"dataset", "kpis", "attention", "crm", "overview"},
            {"overdue", "due_today", "negative_margin", "no_salesperson", "no_customer"},
        ),
    ],
)
def test_home_leaves_out_what_the_user_may_not_see(
    client: TestClient, db: Session, make_account, role: str, sections: set[str], kinds: set[str]
) -> None:
    from tests.test_pipeline import WORKBOOK, load

    load(db, WORKBOOK)
    make_account(role=role).sign_in(client)
    client.post("/api/enquiries/samples")
    home = client.get("/api/home").json()
    assert {name for name, section in home.items() if section} == sections
    assert {item["kind"] for item in home["attention"]["data"]["items"]} == kinds
