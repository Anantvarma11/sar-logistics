"""The rules against gaining extra access, the audit history and the password rules."""

import threading
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app import cli
from app.access import roles, users
from app.access.checks import permissions_of
from app.access.permissions import BUILT_IN_ROLES, is_administrative
from app.access.rules import count_administrators
from app.auth.passwords import generate_password, password_problem
from app.core.clock import utc_now
from app.core.errors import AppError
from app.models import AuditEvent, AuthSession, Enquiry, Role, User, UserRole
from tests.conftest import Account, Clock
from tests.test_crm import FORM, add, move
from tests.test_login import answer_prompts, try_login


def role_id(db: Session, key: str):
    return db.scalar(select(Role.id).where(Role.key == key))


def held(db: Session, account: Account) -> set[str]:
    query = select(Role.key).join(UserRole, UserRole.role_id == Role.id)
    return set(db.scalars(query.where(UserRole.user_id == account.user.id)))


def refused(change: Callable[[], object], db: Session, code: str = "access_rule") -> str:
    with pytest.raises(AppError) as error:
        change()
    db.rollback()
    assert error.value.code == code
    return error.value.message


def actions(db: Session) -> list[str]:
    return list(db.scalars(select(AuditEvent.action).order_by(AuditEvent.occurred_at)))


@pytest.fixture
def admin(make_account) -> Account:
    return make_account("admin", role="administrator")


@pytest.fixture
def helper(db: Session, admin: Account, make_account) -> Account:
    """Can manage users and roles, but holds little else."""
    account = make_account("helper", role="salesperson")
    keys = ["users.manage", "roles.manage", "access.view"]
    role = roles.add_role(db, admin.user, "Helpdesk", "", keys, utc_now())
    ids = [role.id, role_id(db, "salesperson")]
    users.set_roles(db, admin.user, account.user.id, ids, utc_now())
    return account


# --- 1. Nobody changes their own access ---


def test_nobody_changes_their_own_roles_or_deactivates_themselves(
    db: Session, admin: Account, make_account
) -> None:
    make_account("second", role="administrator")  # so the last-administrator rule isn't the reason
    me, now = admin.user, utc_now()
    for change in (
        lambda: users.set_roles(db, me, me.id, [role_id(db, "analyst")], now),
        lambda: users.set_roles(db, me, me.id, [], now),
        lambda: users.set_active(db, me, me.id, False, now),
        lambda: users.reset_password(db, me, me.id, now),
    ):
        assert "Ask another administrator" in refused(change, db)
    assert held(db, admin) == {"administrator"}


def test_nobody_edits_a_role_they_hold(db: Session, helper: Account) -> None:
    role = db.scalar(select(Role).where(Role.name == "Helpdesk"))
    message = refused(
        lambda: roles.edit_role(db, helper.user, role.id, "Mine", "", ["users.manage"], utc_now()),
        db,
    )
    assert "You hold this role" in message


# --- 2. Nobody gives what they don't have ---


def test_nobody_gives_a_permission_they_do_not_have(
    db: Session, helper: Account, make_account
) -> None:
    other, now = make_account("other", role="salesperson"), utc_now()
    salesperson = role_id(db, "salesperson")
    for key in ("administrator", "manager", "analyst", "reviewer"):
        ids = [salesperson, role_id(db, key)]
        change = lambda ids=ids: users.set_roles(db, helper.user, other.user.id, ids, now)  # noqa: E731
        assert "You can't give a permission you don't have" in refused(change, db)
        change = lambda ids=ids: users.add_user(db, helper.user, "new", "New", ids, now)  # noqa: E731
        refused(change, db)
    refused(lambda: roles.add_role(db, helper.user, "X", "", ["org.manage"], now), db)
    mine = roles.add_role(db, helper.user, "Viewers", "", ["dashboard.view"], now)
    keys = ["dashboard.view", "security.manage"]
    refused(lambda: roles.edit_role(db, helper.user, mine.id, "Viewers", "", keys, now), db)
    assert held(db, other) == {"salesperson"}
    assert db.scalar(select(func.count()).select_from(User)) == 3
    # What they do have, they can give.
    users.set_roles(db, helper.user, other.user.id, [salesperson, mine.id], now)


# --- 3. Nobody controls someone who can do more ---


def test_nobody_controls_a_user_who_can_do_more(
    db: Session, admin: Account, helper: Account, make_account
) -> None:
    analyst, now = make_account("analyst", role="analyst"), utc_now()
    for target in (admin, analyst):
        user_id = target.user.id
        for change in (
            lambda user_id=user_id: users.reset_password(db, helper.user, user_id, now),
            lambda user_id=user_id: users.set_active(db, helper.user, user_id, False, now),
            lambda user_id=user_id: users.sign_out_everywhere(db, helper.user, user_id, now),
            lambda user_id=user_id: users.set_roles(db, helper.user, user_id, [], now),
        ):
            assert "a permission that you don't have" in refused(change, db)
    seller = make_account("seller", role="salesperson")
    assert users.reset_password(db, helper.user, seller.user.id, now)


# --- 4. One administrator always remains ---


def test_the_last_administrator_stays(db: Session, admin: Account, make_account) -> None:
    now = utc_now()
    # None of these three counts as an administrator who can take over.
    make_account("former", role="administrator", is_active=False)
    make_account("sample", role="administrator", is_sample=True)
    make_account("shared", role="administrator", is_shared=True)
    assert count_administrators(db) == 1
    # Only another account can remove an administrator, and the command line can too.
    change = lambda: users.change_roles(db, None, admin.user, [], now)  # noqa: E731
    assert refused(change, db) == "At least one active Administrator must remain."
    refused(lambda: users.set_shared(db, admin.user, True, now), db)
    second = make_account("second", role="administrator")
    users.set_active(db, second.user, admin.user.id, False, now)
    assert count_administrators(db) == 1


@pytest.mark.parametrize("how", ["roles", "deactivate"])
def test_two_administrators_cannot_remove_each_other_at_once(
    db: Session, engine: Engine, make_account, how: str
) -> None:
    pair = [make_account(name, role="administrator") for name in ("first", "second")]
    for _ in range(6):
        barrier, results = threading.Barrier(2), []

        def remove(actor: Account, target: Account, barrier=barrier, results=results) -> None:
            with Session(engine, expire_on_commit=False) as session:
                user = session.get(User, actor.user.id)
                barrier.wait()
                try:
                    if how == "roles":
                        users.set_roles(session, user, target.user.id, [], utc_now())
                    else:
                        users.set_active(session, user, target.user.id, False, utc_now())
                    results.append("removed")
                except AppError as error:
                    results.append(error.code)

        threads = [threading.Thread(target=remove, args=(a, b)) for a, b in (pair, pair[::-1])]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert sorted(results) == ["access_rule", "removed"]
        db.expire_all()
        assert count_administrators(db) == 1
        for account in pair:  # both are administrators again for the next round
            user = db.get(User, account.user.id, populate_existing=True)
            user.is_active = True
            users.change_roles(db, None, user, [role_id(db, "administrator")], utc_now())
        db.commit()


# --- 5. Shared accounts ---


def test_a_shared_account_never_holds_an_administrative_permission(
    db: Session, admin: Account, make_account
) -> None:
    shared, now = make_account("shared", is_shared=True), utc_now()
    for key, role in BUILT_IN_ROLES.items():
        change = lambda key=key: users.set_roles(  # noqa: E731
            db, admin.user, shared.user.id, [role_id(db, key)], now
        )
        if any(is_administrative(p) for p in role.permissions):
            assert "A shared account can't have" in refused(change, db)
        else:
            change()
    # Nor through an edit of a role it already holds, nor by being marked as shared later.
    custom = roles.add_role(db, admin.user, "Desk", "", ["data.view"], now)
    users.set_roles(db, admin.user, shared.user.id, [custom.id], now)
    keys = ["data.view", "support.manage"]
    refused(lambda: roles.edit_role(db, admin.user, custom.id, "Desk", "", keys, now), db)
    manager = make_account("manager", role="manager")
    refused(lambda: users.set_shared(db, manager.user, True, now), db)
    assert permissions_of(db, shared.user.id) == {"data.view"}


def test_a_shared_account_cannot_change_its_password(
    client: TestClient, db: Session, admin: Account, make_account
) -> None:
    shared = make_account("shared", is_shared=True)
    shared.sign_in(client)
    body = {"current_password": shared.password, "new_password": "a-long-new-password"}
    response = client.post("/api/auth/password", json=body)
    assert (response.status_code, response.json()["error"]["code"]) == (403, "shared_account")
    # An administrator can. It must not then ask for a change that nobody is allowed to make.
    password = users.reset_password(db, admin.user, shared.user.id, utc_now())
    assert client.get("/api/auth/me").status_code == 401
    signed_in = try_login(client, "shared", password)
    assert signed_in.status_code == 200 and not signed_in.json()["must_change_password"]


# --- 6. Sample users ---


def test_a_sample_user_can_never_sign_in(client: TestClient, db: Session, make_account) -> None:
    sample = make_account("sample", is_sample=True)
    wrong, right = try_login(client, "nobody", "x"), try_login(client, "sample", sample.password)
    assert wrong.status_code == right.status_code == 401
    assert wrong.json()["error"]["message"] == right.json()["error"]["message"]
    assert db.scalar(select(func.count()).select_from(AuthSession)) == 0


# --- Changes apply at once ---


def test_a_permission_removed_during_a_session_is_gone_at_once(
    client: TestClient, db: Session, admin: Account, make_account
) -> None:
    analyst = make_account("analyst", role="analyst")
    analyst.sign_in(client)
    assert client.get("/api/batches").status_code == 200
    users.set_roles(db, admin.user, analyst.user.id, [], utc_now())
    response = client.get("/api/batches")
    assert (response.status_code, response.json()["error"]["code"]) == (403, "forbidden")
    assert client.get("/api/auth/me").json()["permissions"] == []
    users.set_active(db, admin.user, analyst.user.id, False, utc_now())
    assert client.get("/api/auth/me").status_code == 401


def test_several_roles_add_up(db: Session, admin: Account, make_account) -> None:
    person = make_account("person", role="salesperson")
    ids = [role_id(db, "salesperson"), role_id(db, "analyst")]
    users.set_roles(db, admin.user, person.user.id, ids, utc_now())
    both = BUILT_IN_ROLES["salesperson"].permissions | BUILT_IN_ROLES["analyst"].permissions
    assert permissions_of(db, person.user.id) == both


# --- Custom roles ---


def test_custom_roles(db: Session, admin: Account, make_account) -> None:
    now, me = utc_now(), admin.user
    analyst = role_id(db, "analyst")
    refused(lambda: roles.edit_role(db, me, analyst, "Analyst", "", [], now), db)
    refused(lambda: roles.delete_role(db, me, analyst, now), db)
    refused(lambda: roles.add_role(db, me, "aNALYST", "", [], now), db, "role_name_taken")

    custom = roles.add_role(db, me, "Auditor", "Looks only", ["data.view", "org.view"], now)
    seller = make_account("seller", role="salesperson")  # already has org.view
    other = make_account("other", role="analyst")
    for account, key in ((seller, "salesperson"), (other, "analyst")):
        ids = [custom.id, role_id(db, key)]
        users.set_roles(db, me, account.user.id, ids, now)
    effect = roles.preview_edit(db, me, custom.id, ["org.view", "crm.view"])
    # The analyst has data.view anyway, and the salesperson has crm.view anyway.
    assert (effect.people, effect.gained, effect.lost) == (2, {"crm.view": 1}, {"data.view": 1})
    roles.edit_role(db, me, custom.id, "Auditor", "Looks only", ["org.view", "crm.view"], now)
    assert "data.view" not in permissions_of(db, seller.user.id)
    assert "2 people hold this role" in refused(
        lambda: roles.delete_role(db, me, custom.id, now), db, "role_in_use"
    )
    for account in (seller, other):
        users.set_roles(db, me, account.user.id, [analyst], now)
    roles.delete_role(db, me, custom.id, now)
    assert db.get(Role, custom.id) is None


# --- Audit history ---


def test_what_is_recorded(client: TestClient, db: Session, clock: Clock, admin: Account) -> None:
    def step() -> None:
        clock.advance(seconds=1)

    try_login(client, "admin", "wrong password")
    try_login(client, "nobody", "wrong password")  # an unknown name leaves no event
    step()
    admin.sign_in(client)
    step()
    enquiry = add(client)
    step()
    assert move(client, enquiry["id"], "New", "Quoted").status_code == 200
    step()
    assert move(client, enquiry["id"], "New", "Quoted").status_code == 409  # changes nothing
    client.post("/api/enquiries/samples")
    step()
    client.post("/api/auth/logout")
    expected = [
        "auth.sign_in_failed", "auth.signed_in", "enquiry.created", "enquiry.moved",
        "enquiry.samples_added", "auth.signed_out",
    ]  # fmt: skip
    assert actions(db) == expected
    events = db.scalars(select(AuditEvent).order_by(AuditEvent.occurred_at)).all()
    assert events[0].actor_user_id is None and events[0].actor_label == "Not signed in"
    assert events[3].details == {"from": "New", "to": "Quoted"}
    assert all(event.request_id for event in events)
    stored = "\n".join(db.scalars(text("SELECT a::text FROM audit_events a")))
    for private in (FORM["customer"], FORM["contact"], admin.password, admin.user.password_hash):
        assert private not in stored


@pytest.mark.parametrize(
    "statement", ["UPDATE audit_events SET action = 'x'", "DELETE FROM audit_events"]
)
def test_the_database_refuses_to_change_the_history(
    client: TestClient, db: Session, admin: Account, statement: str
) -> None:
    admin.sign_in(client)
    with pytest.raises(DBAPIError, match="cannot be changed"):
        db.execute(text(statement))
    db.rollback()
    assert actions(db) == ["auth.signed_in"]


def test_a_change_and_its_event_are_saved_together_or_not_at_all(
    signed_in: TestClient,
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
    admin: Account,
    make_account,
) -> None:
    from app.crm import service

    def broken(*_: object) -> None:
        raise RuntimeError

    before = actions(db)
    person = make_account("person", role="analyst")
    monkeypatch.setattr(service, "record", broken)
    monkeypatch.setattr(users, "record", broken)
    assert signed_in.post("/api/enquiries", json=FORM).status_code == 500
    with pytest.raises(RuntimeError):
        users.set_roles(db, admin.user, person.user.id, [], utc_now())
    db.rollback()
    assert db.scalar(select(func.count()).select_from(Enquiry)) == 0
    assert held(db, person) == {"analyst"}
    monkeypatch.undo()

    # And the other way round: when saving the change fails, no event is left behind.
    monkeypatch.setattr(service, "record_event", broken)
    assert signed_in.post("/api/enquiries", json=FORM).status_code == 500
    assert actions(db) == before


# --- Passwords ---


@pytest.mark.parametrize(
    ("password", "problem"),
    [
        ("7 chars", "at least 8"),
        ("8 chars!", None),
        ("पासवर्ड!", None),
        ("x" * 128, None),
        ("x" * 129, "at most 128"),
        ("Test.User", "same as the username"),
        ("Password123", "too common"),
        ("QWERTYUIOP", "too common"),
    ],
)
def test_the_password_rule(password: str, problem: str | None) -> None:
    found = password_problem(password, "test.user")
    assert (found is None) if problem is None else (problem in found)


def test_a_generated_password_is_long_and_different_each_time() -> None:
    made = {generate_password() for _ in range(50)}
    assert len(made) == 50 and all(len(password) == 24 for password in made)


def test_changing_a_password(client: TestClient, db: Session, account: Account) -> None:
    elsewhere = TestClient(client.app)
    account.sign_in(elsewhere)
    account.sign_in(client)
    old_cookie = client.cookies["sar_session"]

    def change(current: str, new: str):
        body = {"current_password": current, "new_password": new}
        return client.post("/api/auth/password", json=body)

    assert change("wrong password", "a-new-password").json()["error"]["code"] == "wrong_password"
    for weak in ("short", "password1", account.username, account.password):
        assert change(account.password, weak).json()["error"]["code"] == "weak_password"
    assert change(account.password, "a-new-password").status_code == 200
    assert client.cookies["sar_session"] != old_cookie
    assert client.get("/api/auth/me").status_code == 200
    assert elsewhere.get("/api/auth/me").status_code == 401
    client.cookies.set("sar_session", old_cookie)
    assert client.get("/api/auth/me").status_code == 401
    assert try_login(client, account.username, account.password).status_code == 401
    assert "auth.password_changed" in actions(db)


def test_wrong_current_passwords_count_towards_the_login_limit(
    signed_in: TestClient, account: Account
) -> None:
    body = {"current_password": "wrong password", "new_password": "a-new-password"}
    codes = [signed_in.post("/api/auth/password", json=body).status_code for _ in range(6)]
    assert codes == [422] * 5 + [429]
    assert try_login(signed_in, account.username, account.password).status_code == 429


def test_a_temporary_password_must_be_changed_first(
    client: TestClient, db: Session, admin: Account
) -> None:
    ids = [role_id(db, "analyst")]
    _, temporary = users.add_user(db, admin.user, "New.Person", "New Person", ids, utc_now())
    assert try_login(client, "new.person", temporary).json()["must_change_password"]
    response = client.get("/api/home")
    assert response.json()["error"]["code"] == "password_change_required"
    body = {"current_password": temporary, "new_password": "my-own-password"}
    assert not client.post("/api/auth/password", json=body).json()["must_change_password"]
    assert client.get("/api/home").status_code == 200


# --- Command line ---


def test_commands_for_accounts(
    client: TestClient, db: Session, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    new = ["create-user", "--generate-password", "--username"]
    assert cli.main([*new, "Owner", "--role", "administrator"]) == 0
    password = capsys.readouterr().out.strip().split()[-1]
    assert len(password) == 24
    assert try_login(client, "owner", password).json()["roles"][0]["name"] == "Administrator"
    assert cli.main([*new, "boss", "--role", "administrator", "--shared"]) == 1
    assert "A shared account can't have" in capsys.readouterr().err
    assert db.scalar(select(func.count()).select_from(User)) == 1

    answer_prompts(monkeypatch, "eight888", "eight888")
    assert cli.main(["create-user", "--username", "reviewer"]) == 0
    assert cli.main(["set-shared", "--username", "reviewer"]) == 0
    reviewer = try_login(client, "reviewer", "eight888").json()
    assert reviewer["is_shared"] and [r["name"] for r in reviewer["roles"]] == ["Reviewer"]
    assert cli.main(["grant-role", "--username", "reviewer", "--role", "manager"]) == 1
    assert cli.main(["grant-role", "--username", "reviewer", "--role", "analyst"]) == 0
    assert cli.main(["set-shared", "--username", "owner"]) == 1
    labels = set(
        db.scalars(select(AuditEvent.actor_label).where(AuditEvent.actor_user_id.is_(None)))
    )
    assert labels == {"Command line"}
    stored = "\n".join(db.scalars(text("SELECT a::text FROM audit_events a")))
    assert password not in stored
