"""Enquiries: the form, stage moves, follow-ups, samples and who can see what."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from itertools import product
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.crm.samples import SAMPLES
from app.crm.schemas import StageMove
from app.crm.service import move_enquiry
from app.crm.stages import STAGES, can_move, follow_up_status
from app.main import app
from app.models import Enquiry, EnquiryEvent, User
from tests.conftest import Account, Clock

ALLOWED = {("New", "Quoted"), ("Quoted", "Won"), ("Quoted", "Lost")}
FORM = {
    "customer": "Example Foods",
    "contact": "buyer@example.com",
    "mode": "Sea",
    "origin": "Kochi",
    "destination": "Hamburg",
    "expected_volume": "12.50",
    "volume_unit": "CBM",
    "follow_up_date": "2026-01-15",
    "owner_name": "Test Owner",
}
# The moves that take a new enquiry to each stage.
PATH = {"New": [], "Quoted": ["Quoted"], "Won": ["Quoted", "Won"], "Lost": ["Quoted", "Lost"]}


def add(client: TestClient, **changes) -> dict:
    response = client.post("/api/enquiries", json=FORM | changes)
    assert response.status_code == 201, response.text
    return response.json()


def move(client: TestClient, enquiry_id: str, old: str, new: str):
    body = {"from_stage": old, "to_stage": new}
    return client.post(f"/api/enquiries/{enquiry_id}/stage", json=body)


def add_at(client: TestClient, stage: str, **changes) -> dict:
    enquiry, old = add(client, **changes), "New"
    for new in PATH[stage]:
        response = move(client, enquiry["id"], old, new)
        assert response.status_code == 200
        enquiry, old = response.json(), new
    return enquiry


def error_code(response) -> str:
    return response.json()["error"]["code"]


# --- C1: the form ---


def test_an_enquiry_keeps_every_field(signed_in: TestClient) -> None:
    added = add(signed_in, customer="  Example \n  Foods ")
    assert added["stage"] == "New" and not added["is_sample"]
    found = signed_in.get(f"/api/enquiries/{added['id']}").json()
    assert found == added
    assert {name: found[name] for name in FORM} == FORM
    assert [(e["from_stage"], e["to_stage"]) for e in found["history"]] == [(None, "New")]


@pytest.mark.parametrize("name", FORM)
def test_every_field_is_required(signed_in: TestClient, name: str) -> None:
    without = {key: value for key, value in FORM.items() if key != name}
    for body in (without, FORM | {name: None}, FORM | {name: ""}):
        response = signed_in.post("/api/enquiries", json=body)
        assert response.status_code == 422
        assert [f["field"] for f in response.json()["error"]["details"]["fields"]] == [name]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("customer", "   "),
        ("customer", "x" * 121),
        ("customer", "a\x00b"),
        ("mode", "Road"),
        ("mode", "sea"),
        ("expected_volume", "0"),
        ("expected_volume", "-1"),
        ("expected_volume", "1.234"),
        ("expected_volume", "12345678901"),
        ("expected_volume", "NaN"),
        ("volume_unit", "boxes"),
        ("follow_up_date", "2026-02-30"),
        ("follow_up_date", "15/01/2026"),
        ("stage", "Won"),
        ("is_sample", True),
        ("created_by_user_id", "00000000-0000-0000-0000-000000000000"),
    ],
)
def test_wrong_values_are_refused_when_adding_and_editing(
    signed_in: TestClient, db: Session, name: str, value: object
) -> None:
    assert signed_in.post("/api/enquiries", json=FORM | {name: value}).status_code == 422
    assert db.scalar(select(func.count()).select_from(Enquiry)) == 0
    added = add(signed_in)
    response = signed_in.patch(f"/api/enquiries/{added['id']}", json={name: value})
    assert response.status_code == 422
    assert signed_in.get(f"/api/enquiries/{added['id']}").json() == added


def test_editing_changes_only_what_was_sent(signed_in: TestClient, clock: Clock) -> None:
    added = add(signed_in)
    clock.advance(minutes=5)
    changes = {"follow_up_date": "2026-02-01", "expected_volume": "7"}
    edited = signed_in.patch(f"/api/enquiries/{added['id']}", json=changes).json()
    assert (edited["follow_up_date"], edited["expected_volume"]) == ("2026-02-01", "7.00")
    unchanged = set(FORM) - set(changes)
    assert {name: edited[name] for name in unchanged} == {name: FORM[name] for name in unchanged}
    assert edited["updated_at"] > added["updated_at"] and edited["history"] == added["history"]


@pytest.mark.parametrize("stage", STAGES)
def test_only_open_enquiries_can_be_edited(signed_in: TestClient, stage: str) -> None:
    enquiry = add_at(signed_in, stage)
    response = signed_in.patch(f"/api/enquiries/{enquiry['id']}", json={"origin": "Kandla"})
    if stage in ("New", "Quoted"):
        assert response.status_code == 200 and response.json()["origin"] == "Kandla"
    else:
        assert response.status_code == 409 and error_code(response) == "enquiry_closed"
        assert signed_in.get(f"/api/enquiries/{enquiry['id']}").json() == enquiry


# --- C2: stage moves ---


@pytest.mark.parametrize(("old", "new"), list(product(STAGES, STAGES)))
def test_every_pair_of_stages(signed_in: TestClient, old: str, new: str) -> None:
    enquiry = add_at(signed_in, old)
    response = move(signed_in, enquiry["id"], old, new)
    after = signed_in.get(f"/api/enquiries/{enquiry['id']}").json()
    assert can_move(old, new) == ((old, new) in ALLOWED) == (new in enquiry["next_stages"])
    if (old, new) in ALLOWED:
        assert response.status_code == 200 and response.json() == after
        assert after["stage"] == new
        assert after["history"][:-1] == enquiry["history"]
        last = after["history"][-1]
        assert (last["from_stage"], last["to_stage"]) == (old, new)
        assert last["changed_by"] == "Test User"
    else:
        assert response.status_code == 409 and error_code(response) == "move_not_allowed"
        assert after == enquiry


def test_a_move_from_an_old_screen_is_refused(signed_in: TestClient) -> None:
    enquiry = add_at(signed_in, "Won")
    response = move(signed_in, enquiry["id"], "Quoted", "Lost")
    assert response.status_code == 409 and error_code(response) == "stage_changed"
    assert response.json()["error"]["details"] == {"stage": "Won"}
    assert signed_in.get(f"/api/enquiries/{enquiry['id']}").json() == enquiry


@pytest.fixture
def two_browsers(signed_in: TestClient, account: Account) -> Iterator[list[TestClient]]:
    """Two people sharing the reviewer account, each with their own session."""
    with TestClient(app) as second:
        account.sign_in(second)
        assert second.cookies["sar_session"] != signed_in.cookies["sar_session"]
        yield [signed_in, second]


@pytest.mark.parametrize("moves", [("Won", "Lost"), ("Won", "Won")])
def test_two_people_moving_the_same_enquiry_at_once(
    two_browsers: list[TestClient], moves: tuple[str, str]
) -> None:
    for _ in range(8):
        enquiry = add_at(two_browsers[0], "Quoted")
        together = Barrier(2)

        def go(client: TestClient, new: str, enquiry_id=enquiry["id"], together=together):
            together.wait()
            return move(client, enquiry_id, "Quoted", new)

        with ThreadPoolExecutor(2) as pool:
            answers = list(pool.map(go, two_browsers, moves))
        assert sorted(answer.status_code for answer in answers) == [200, 409]
        winner = next(a for a in answers if a.status_code == 200).json()
        loser = next(a for a in answers if a.status_code == 409)
        assert error_code(loser) == "stage_changed"
        final = two_browsers[0].get(f"/api/enquiries/{enquiry['id']}").json()
        assert final["stage"] == winner["stage"]
        assert [e["to_stage"] for e in final["history"]] == ["New", "Quoted", winner["stage"]]


def test_the_second_move_waits_for_the_first_and_then_finds_the_stage_changed(
    signed_in: TestClient, db: Session, account: Account
) -> None:
    """The same race, held open on purpose: the first move is made but not yet committed."""
    enquiry = add_at(signed_in, "Quoted")
    db.execute(select(Enquiry).where(Enquiry.id == enquiry["id"]).with_for_update())
    with ThreadPoolExecutor(1) as pool:
        second = pool.submit(move, signed_in, enquiry["id"], "Quoted", "Lost")
        with pytest.raises(TimeoutError):
            second.result(timeout=0.5)
        user = db.get(User, account.user.id)
        first = move_enquiry(
            db,
            user,
            enquiry["id"],
            StageMove(from_stage="Quoted", to_stage="Won"),
            datetime.now(UTC),
        )
        assert first.stage == "Won"
        response = second.result(timeout=10)
    assert response.status_code == 409 and error_code(response) == "stage_changed"
    assert signed_in.get(f"/api/enquiries/{enquiry['id']}").json()["stage"] == "Won"


# --- C3: follow-ups ---


def test_follow_ups_on_either_side_of_midnight_in_india(
    signed_in: TestClient, clock: Clock, account: Account
) -> None:
    for day in ("2026-03-09", "2026-03-10", "2026-03-11"):
        add(signed_in, customer=day, follow_up_date=day)

    def lists(moment: datetime) -> dict:
        clock.now = moment
        account.sign_in(signed_in)
        body = signed_in.get("/api/enquiries").json()
        found = {"date": body["today"]}
        for view in ("overdue", "today", "upcoming"):
            rows = signed_in.get("/api/enquiries", params={"view": view}).json()["enquiries"]
            found[view] = [row["customer"] for row in rows]
            assert body["counts"]["follow_ups"][view] == len(rows)
        return found

    # 23:59 on 10 March in India is 18:29 UTC. Two minutes later it is 11 March there, not in UTC.
    assert lists(datetime(2026, 3, 10, 18, 29, tzinfo=UTC)) == {
        "date": "2026-03-10",
        "overdue": ["2026-03-09"],
        "today": ["2026-03-10"],
        "upcoming": ["2026-03-11"],
    }
    assert lists(datetime(2026, 3, 10, 18, 31, tzinfo=UTC)) == {
        "date": "2026-03-11",
        "overdue": ["2026-03-09", "2026-03-10"],
        "today": ["2026-03-11"],
        "upcoming": [],
    }


def test_won_and_lost_are_never_followed_up(signed_in: TestClient) -> None:
    for stage in STAGES:
        add_at(signed_in, stage, follow_up_date="2020-01-01")
    body = signed_in.get("/api/enquiries", params={"view": "overdue"}).json()
    assert {row["stage"] for row in body["enquiries"]} == {"New", "Quoted"}
    assert body["counts"]["follow_ups"] == {"overdue": 2, "today": 0, "upcoming": 0}
    assert body["counts"]["total"] == 4 and set(body["counts"]["stages"].values()) == {1}
    for day in (date(2020, 1, 1), date(2026, 1, 1), date(2030, 1, 1)):
        assert follow_up_status("Won", day, date(2026, 1, 1)) is None
        assert follow_up_status("Lost", day, date(2026, 1, 1)) is None


def test_the_list_can_be_filtered_and_its_counts_stay_whole(signed_in: TestClient) -> None:
    for stage in STAGES:
        add_at(signed_in, stage)
    every = signed_in.get("/api/enquiries").json()
    won = signed_in.get("/api/enquiries", params={"stage": "Won"}).json()
    assert [row["stage"] for row in won["enquiries"]] == ["Won"]
    assert won["counts"] == every["counts"]
    for wrong in ({"stage": "Closed"}, {"view": "late"}):
        assert signed_in.get("/api/enquiries", params=wrong).status_code == 422


# --- Samples ---


def test_samples_are_labelled_and_never_added_twice(
    signed_in: TestClient, db: Session, clock: Clock
) -> None:
    assert signed_in.get("/api/enquiries").json()["counts"]["total"] == 0
    assert signed_in.post("/api/enquiries/samples").json() == {"added": len(SAMPLES)}
    body = signed_in.get("/api/enquiries").json()
    assert all(row["is_sample"] for row in body["enquiries"])
    assert body["counts"]["samples"] == len(SAMPLES)
    assert min(*body["counts"]["follow_ups"].values(), *body["counts"]["stages"].values()) >= 1
    for row in body["enquiries"]:
        history = signed_in.get(f"/api/enquiries/{row['id']}").json()["history"]
        assert [event["to_stage"] for event in history] == ["New", *PATH[row["stage"]]]

    events = db.scalar(select(func.count()).select_from(EnquiryEvent))
    clock.advance(minutes=30)
    assert signed_in.post("/api/enquiries/samples").json() == {"added": 0}
    assert signed_in.get("/api/enquiries").json() == body
    assert db.scalar(select(func.count()).select_from(EnquiryEvent)) == events


# --- Ownership ---


def test_one_user_cannot_see_or_change_anothers_enquiry(
    signed_in: TestClient, make_account, clock: Clock
) -> None:
    enquiry = add(signed_in)
    signed_in.post("/api/enquiries/samples")
    with TestClient(app) as other:
        make_account("second").sign_in(other)
        body = other.get("/api/enquiries").json()
        assert body["enquiries"] == [] and body["counts"]["total"] == 0
        assert other.get("/api/home").json()["crm"]["data"]["counts"] == body["counts"]
        path = f"/api/enquiries/{enquiry['id']}"
        for response in (
            other.get(path),
            other.patch(path, json={"origin": "Kandla"}),
            move(other, enquiry["id"], "New", "Quoted"),
            move(other, enquiry["id"], "Won", "New"),
        ):
            assert response.status_code == 404 and error_code(response) == "enquiry_not_found"
        # Both can have the samples, as separate copies.
        assert other.post("/api/enquiries/samples").json() == {"added": len(SAMPLES)}
    assert signed_in.get(path).json() == enquiry


def test_a_past_follow_up_date_is_accepted_and_overdue(signed_in: TestClient, clock: Clock) -> None:
    yesterday = clock.now.date() - timedelta(days=2)
    assert add(signed_in, follow_up_date=yesterday.isoformat())["follow_up"] == "overdue"
