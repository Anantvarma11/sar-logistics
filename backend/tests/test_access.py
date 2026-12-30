"""Every private endpoint must refuse a visitor without a valid session."""

import secrets
import uuid

import pytest
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app, create_app
from tests.conftest import Account, Clock

PUBLIC = {("GET", "/api/health"), ("POST", "/api/auth/login")}
COOKIE = "sar_session"


def api_endpoints(target: FastAPI) -> set[tuple[str, str]]:
    return {
        (method, route.path)
        for route in iter_route_contexts(target.routes)
        if route.path and route.path.startswith("/api")
        for method in route.methods or ()
    }


def endpoints_without_401(target: FastAPI, client: TestClient) -> set[tuple[str, str]]:
    open_endpoints = set()
    for method, path in api_endpoints(target):
        url = "/".join(str(uuid.uuid4()) if p.startswith("{") else p for p in path.split("/"))
        if client.request(method, url).status_code != 401:
            open_endpoints.add((method, path))
    return open_endpoints


def test_only_health_and_login_are_public(client: TestClient) -> None:
    assert ("GET", "/api/auth/me") in api_endpoints(app)
    assert endpoints_without_401(app, client) == PUBLIC


def test_this_check_notices_a_new_unprotected_endpoint(db: Session) -> None:
    changed = create_app()

    @changed.get("/api/forgotten/{item_id}", include_in_schema=False)
    def forgotten(item_id: str) -> dict[str, str]:
        return {"item": item_id}

    found = endpoints_without_401(changed, TestClient(changed))
    assert found == PUBLIC | {("GET", "/api/forgotten/{item_id}")}


@pytest.mark.parametrize("problem", ["random", "expired", "idle", "revoked", "inactive"])
def test_invalid_sessions_are_refused_everywhere(
    client: TestClient, db: Session, clock: Clock, account: Account, problem: str
) -> None:
    account.sign_in(client)
    assert client.get("/api/auth/me").status_code == 200

    if problem == "random":
        client.cookies.clear()
        client.cookies.set(COOKIE, secrets.token_urlsafe(32))
    elif problem == "expired":
        # Stay active the whole time, so that only the 12-hour limit can end the session.
        for _ in range(11):
            clock.advance(hours=1)
            assert client.get("/api/auth/me").status_code == 200
        clock.advance(hours=1)
    elif problem == "idle":
        clock.advance(hours=2)
    elif problem == "revoked":
        token = client.cookies[COOKIE]
        assert client.post("/api/auth/logout").status_code == 204
        client.cookies.set(COOKIE, token)
    else:
        db.merge(account.user).is_active = False
        db.commit()

    assert client.cookies.get(COOKIE)
    assert endpoints_without_401(app, client) == PUBLIC


def test_activity_keeps_a_session_alive(client: TestClient, clock: Clock, account: Account) -> None:
    account.sign_in(client)
    for _ in range(3):
        clock.advance(hours=1, minutes=50)
        assert client.get("/api/auth/me").status_code == 200
