"""Home must agree with the pages it links to, and one bad section can't hide the rest."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import home as home_module
from app.core.clock import india_date
from tests.conftest import Clock
from tests.test_crm import add, add_at
from tests.test_dashboard import EVERY_FILE
from tests.test_data_hub import upload
from tests.test_pipeline import SHIPMENTS, WORKBOOK, load

SECTIONS = {"dataset", "kpis", "attention", "crm", "overview", "activity"}
# Where each line of "Needs attention" leads, and where that page keeps its count.
DESTINATIONS = {
    "overdue": lambda c, b, _: len(c.get("/api/enquiries?view=overdue").json()["enquiries"]),
    "due_today": lambda c, b, _: len(c.get("/api/enquiries?view=today").json()["enquiries"]),
    "held": lambda c, b, _: c.get(f"/api/batches/{b}/records?row_status=held").json()["total_rows"],
    "corrections": lambda c, b, _: c.get(f"/api/batches/{b}/corrections").json()["count"],
    "question": lambda c, b, item: next(
        group["count"]
        for group in c.get(f"/api/batches/{b}/quality").json()["issues"]
        if group["rule_code"] == item["rule_code"]
    ),
}
for _kind in ("negative_margin", "no_salesperson", "no_customer"):
    DESTINATIONS[_kind] = lambda c, b, item: c.get(
        "/api/shipments", params={"batch_id": b, "exception": item["kind"]}
    ).json()["totals"]["jobs"]


def get_home(client: TestClient) -> dict:
    response = client.get("/api/home")
    assert response.status_code == 200, response.text
    return response.json()


@EVERY_FILE
def test_home_agrees_with_every_page(signed_in: TestClient, db: Session, path: Path) -> None:
    batch_id = load(db, path).batch.id
    signed_in.post("/api/enquiries/samples")
    home = get_home(signed_in)
    assert {name: part["status"] for name, part in home.items()} == dict.fromkeys(SECTIONS, "ready")

    batch = signed_in.get(f"/api/batches/{batch_id}").json()
    dashboard = signed_in.get("/api/dashboard", params={"batch_id": batch_id}).json()
    enquiries = signed_in.get("/api/enquiries").json()
    assert home["dataset"]["data"] == batch
    assert home["kpis"]["data"] == {
        "kpis": dashboard["kpis"],
        "rows_received": batch["rows_received"],
        "quality_score_pct": batch["quality_score_pct"],
    }
    overview = home["overview"]["data"]
    assert overview["by_month"] == dashboard["by_month"]
    assert overview["by_zone"]["rows"] == dashboard["by_zone"]["rows"][:5]
    assert home["crm"]["data"]["counts"] == enquiries["counts"]
    assert home["activity"]["data"] == signed_in.get("/api/batches").json()["batches"]


@EVERY_FILE
def test_every_line_leads_to_the_same_count(signed_in: TestClient, db: Session, path: Path) -> None:
    batch_id = load(db, path).batch.id
    signed_in.post("/api/enquiries/samples")
    attention = get_home(signed_in)["attention"]["data"]
    for item in attention["items"]:
        assert item["count"] == DESTINATIONS[item["kind"]](signed_in, batch_id, item) > 0

    order = [item["priority"] for item in attention["items"]]
    assert order == sorted(order, key=["high", "medium", "low"].index)
    report = signed_in.get(f"/api/batches/{batch_id}/quality").json()
    asked = [q["rule_code"] for q in report["open_questions"] if q["rule_code"]]
    assert [i["rule_code"] for i in attention["items"] if i["kind"] == "question"] == asked
    dashboard = signed_in.get("/api/dashboard", params={"batch_id": batch_id}).json()
    unavailable = [e for e in dashboard["exceptions"] if e["status"] == "unavailable"]
    assert attention["cannot_check"] == unavailable
    shown = {item["kind"] for item in attention["items"]}
    if path == SHIPMENTS:
        assert "held" in shown  # the only fictional file with jobs on hold
    for exception in dashboard["exceptions"]:
        if exception["key"] in DESTINATIONS:
            assert (exception["key"] in shown) == (exception["count"] > 0)


def test_urgent_follow_ups_are_open_and_oldest_first(signed_in: TestClient, clock: Clock) -> None:
    today = india_date(clock.now)
    for days, stage in (
        (3, "New"),
        (-2, "Quoted"),
        (0, "New"),
        (-9, "Won"),
        (-5, "New"),
        (8, "New"),
    ):
        date = today.fromordinal(today.toordinal() + days)
        add_at(signed_in, stage, customer=f"Example {days}", follow_up_date=str(date))
    urgent = get_home(signed_in)["crm"]["data"]["urgent"]
    assert [(e["customer"], e["days_overdue"]) for e in urgent] == [
        ("Example -5", 5),
        ("Example -2", 2),
        ("Example 0", 0),
        ("Example 3", 0),
    ]


def test_home_before_anything_is_loaded(signed_in: TestClient) -> None:
    home = get_home(signed_in)
    for name in ("dataset", "kpis", "overview"):
        assert home[name] == {"status": "empty", "data": None}
    assert home["attention"]["data"]["items"] == []
    assert home["attention"]["data"]["checked_at"]
    assert home["activity"] == {"status": "ready", "data": []}
    assert home["crm"]["data"] == {
        "counts": {
            "total": 0,
            "samples": 0,
            "follow_ups": {"overdue": 0, "today": 0, "upcoming": 0},
            "stages": {"New": 0, "Quoted": 0, "Won": 0, "Lost": 0},
        },
        "urgent": [],
    }


@pytest.mark.parametrize("has_shared", [True, False])
def test_an_upload_never_replaces_the_shared_dataset_on_home(
    signed_in: TestClient, db: Session, has_shared: bool
) -> None:
    shared = str(load(db, WORKBOOK).batch.id) if has_shared else None
    assert upload(signed_in).status_code == 201
    add(signed_in)
    home = get_home(signed_in)
    assert home["crm"]["data"]["counts"]["total"] == 1
    assert (home["dataset"]["data"] or {}).get("id") == shared
    # The upload is listed as activity all the same, newest first.
    activity = home["activity"]["data"]
    assert [batch["is_shared"] for batch in activity] == ([False, True] if has_shared else [False])


def test_one_failing_section_leaves_the_others(
    signed_in: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    load(db, WORKBOOK)

    def broken(session: Session, *_: object) -> None:
        session.execute(text("SELECT * FROM a_table_that_does_not_exist"))  # breaks the transaction

    monkeypatch.setattr(home_module, "load_corrections", broken)
    response = signed_in.get("/api/home")
    home = response.json()
    assert home.pop("attention") == {"status": "error", "data": None}
    assert {part["status"] for part in home.values()} == {"ready"}
    assert "a_table_that_does_not_exist" not in response.text

    monkeypatch.undo()
    assert get_home(signed_in)["attention"]["status"] == "ready"
