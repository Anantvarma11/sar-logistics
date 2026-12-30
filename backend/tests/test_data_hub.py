"""The Data Hub through its API: the report, records, corrections, uploads and who can see what."""

import csv
import io
import json
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import pipeline
from app.ingestion.mapping import suggest_mapping
from app.models import RawRecord, UploadBatch
from app.reporting.corrections import safe_cell
from app.validation.rules import RULES
from tests.conftest import Account
from tests.test_access import api_endpoints
from tests.test_pipeline import (
    FIXTURES,
    PRIVATE,
    PRIVATE_WORKBOOK,
    SHIPMENTS,
    WORKBOOK,
    load,
    needs_private_workbook,
    workbooks,
)

CSV_HEADINGS = SHIPMENTS.read_text().splitlines()[0].split(",")
CSV_MAPPING = suggest_mapping(CSV_HEADINGS)


def upload(client: TestClient, path: Path = SHIPMENTS, mapping: dict | None = None, **form):
    form["mapping"] = json.dumps(mapping if mapping is not None else CSV_MAPPING)
    with path.open("rb") as file:
        return client.post("/api/batches", files={"file": (path.name, file)}, data=form)


def all_records(client: TestClient, batch_id, **params) -> list[dict]:
    rows, page = [], 1
    while True:
        query = {"page_size": 100, "page": page, **params}
        body = client.get(f"/api/batches/{batch_id}/records", params=query).json()
        rows += body["rows"]
        page += 1
        if len(rows) >= body["total_rows"]:
            assert len(rows) == body["total_rows"]
            return rows


# --- B1 to B3: the quality report ---


@workbooks
def test_bridge_from_the_api_matches_every_step(
    signed_in: TestClient, db: Session, path: Path, expected_path: Path
) -> None:
    batch = load(db, path).batch
    bridge = signed_in.get(f"/api/batches/{batch.id}/quality").json()["bridge"]
    expected = json.loads(expected_path.read_text())["bridge"]
    assert [[s["key"], s["revenue_paise"], s["gp_paise"]] for s in bridge["steps"]] == expected
    for money, column in (("revenue_paise", 1), ("gp_paise", 2)):
        assert bridge["before"][money] == expected[0][column]
        assert bridge["after"][money] == expected[-1][column]
        assert bridge["change"][money] == sum(step[column] for step in expected[1:-1])


def check_issue_groups(report: dict, expected: dict[str, int]) -> None:
    groups = {group["rule_code"]: group for group in report["issues"]}
    assert {code: group["count"] for code, group in groups.items()} == expected
    for group in groups.values():
        assert len(group["examples"]) >= min(2, group["count"])
        assert group["why"] and set(group["actions"]) <= {"fixed", "excluded", "flagged", "held"}
        assert all(example["reason"] for example in group["examples"])


def test_every_issue_has_a_count_examples_an_action_and_a_reason(
    signed_in: TestClient, db: Session
) -> None:
    for path, name in ((WORKBOOK, "workbook"), (SHIPMENTS, "shipments")):
        expected = json.loads((FIXTURES / f"expected_{name}.json").read_text())["issues"]
        batch = load(db, path).batch
        check_issue_groups(signed_in.get(f"/api/batches/{batch.id}/quality").json(), expected)


@needs_private_workbook
def test_private_workbook_report(signed_in: TestClient, db: Session) -> None:
    expected = json.loads((PRIVATE / "expected_sar_issues.json").read_text())
    batch = load(db, PRIVATE_WORKBOOK).batch
    report = signed_in.get(f"/api/batches/{batch.id}/quality").json()
    check_issue_groups(report, {rule: count for rule, (count, _) in expected.items()})
    assert report["batch"]["quality_score_pct"] == 64.5


def test_a_rule_that_could_not_run_is_not_reported_as_finding_nothing(
    signed_in: TestClient, db: Session
) -> None:
    report = signed_in.get(f"/api/batches/{load(db, WORKBOOK).batch.id}/quality").json()
    others = {rule["rule_code"]: rule for rule in report["other_rules"]}
    assert set(others) == {"R13", "R14", "R15", "R16"}
    assert others["R13"]["status"] == others["R14"]["status"] == "none_found"
    assert others["R16"]["status"] == "unavailable"
    names = [field["name"] for field in others["R16"]["missing_fields"]]
    assert names == ["invoice_date", "payment_date"]
    assert report["batch"]["currency_source"] == "headings"
    unavailable = {field["name"] for field in report["batch"]["unavailable_fields"]}
    assert {"branch", "mode", "direction", "invoice_date", "payment_date", "status"} <= unavailable
    assert any("branch" in q["question"] for q in report["open_questions"])


def test_cancelled_jobs_are_a_question_not_a_silent_choice(
    signed_in: TestClient, db: Session
) -> None:
    expected = json.loads((FIXTURES / "expected_shipments.json").read_text())
    report = signed_in.get(f"/api/batches/{load(db, SHIPMENTS).batch.id}/quality").json()
    counts = [q["count"] for q in report["open_questions"] if "Cancelled" in q["question"]]
    assert counts == [expected["cancelled_jobs"]]


# --- Records ---


@pytest.mark.parametrize("path", [WORKBOOK, SHIPMENTS], ids=["workbook", "csv"])
def test_records_reach_every_row_and_agree_with_the_issue_counts(
    signed_in: TestClient, db: Session, path: Path
) -> None:
    batch = load(db, path).batch
    rows = all_records(signed_in, batch.id)
    assert [row["row_number"] for row in rows] == list(range(2, batch.rows_received + 2))
    report = signed_in.get(f"/api/batches/{batch.id}/quality").json()
    for group in report["issues"]:
        if not group["about_whole_file"]:
            filtered = all_records(signed_in, batch.id, rule=group["rule_code"])
            assert len(filtered) == group["count"], group["rule_code"]
    for status in ("accepted", "excluded", "held"):
        count = len(all_records(signed_in, batch.id, row_status=status))
        assert count == getattr(batch, f"rows_{status}")


def test_every_row_left_out_of_the_totals_says_why(signed_in: TestClient, db: Session) -> None:
    batch = load(db, SHIPMENTS).batch
    held = all_records(signed_in, batch.id, row_status="held")
    assert len(held) == batch.rows_held > 0
    reasons = set()
    for row in held:
        why = [issue["reason"] for issue in row["issues"] if issue["action"] == "held"]
        assert why
        reasons.update(why)
    assert "The currency is missing." in reasons
    assert any("USD" in reason for reason in reasons)
    for row in all_records(signed_in, batch.id, row_status="excluded"):
        assert any(issue["action"] == "excluded" for issue in row["issues"])


def test_raw_view_shows_the_file_and_clean_view_marks_changes(
    signed_in: TestClient, db: Session
) -> None:
    batch = load(db, WORKBOOK).batch
    sheet = openpyxl.load_workbook(WORKBOOK)["Raw Data"]
    headings, *source = sheet.iter_rows(values_only=True)
    url = f"/api/batches/{batch.id}/records"
    raw = signed_in.get(url, params={"view": "raw"}).json()
    assert [column["key"] for column in raw["columns"]] == list(headings)
    for row in raw["rows"]:
        amount = row["cells"]["Revenue (INR)"]
        assert amount["value"] == source[row["row_number"] - 2][8]
        assert ("R02" in amount["rules"]) == (amount["kind"] == "text")

    fixed = signed_in.get(url, params={"rule": "R06"}).json()["rows"][0]["cells"]
    assert fixed["gp_paise"]["rules"] == ["R06"]
    assert (
        fixed["gp_paise"]["value"] == fixed["revenue_paise"]["value"] - fixed["cost_paise"]["value"]
    )
    assert "branch" not in fixed
    nameless = signed_in.get(url, params={"rule": "R07"}).json()["rows"][0]["cells"]
    assert nameless["salesperson"] == {"value": None, "kind": "blank", "rules": ["R07"]}


def test_search_and_sorting(signed_in: TestClient, db: Session) -> None:
    batch = load(db, SHIPMENTS).batch
    assert [
        r["cells"]["job_no"]["value"] for r in all_records(signed_in, batch.id, search="c-0007")
    ] == ["FIC-0007"]
    assert all_records(signed_in, batch.id, search="%") == []
    for sort in ("revenue_paise", "job_date"):
        values = [r["cells"][sort]["value"] for r in all_records(signed_in, batch.id, sort=sort)]
        known = [value for value in values if value is not None]
        assert known == sorted(known) and values[: len(known)] == known
    largest = all_records(signed_in, batch.id, sort="-revenue_paise")[0]
    assert largest["cells"]["revenue_paise"]["value"] == max(v for v in _revenues(signed_in, batch))


def _revenues(client: TestClient, batch: UploadBatch) -> list[int]:
    rows = all_records(client, batch.id)
    return [r["cells"]["revenue_paise"]["value"] or 0 for r in rows]


@pytest.mark.parametrize(
    "params", [{"page_size": 101}, {"page": 0}, {"rule": "R99"}, {"view": "x"}, {"sort": "zone"}]
)
def test_unknown_record_options_are_refused(
    signed_in: TestClient, db: Session, params: dict
) -> None:
    url = f"/api/batches/{load(db, SHIPMENTS).batch.id}/records"
    assert signed_in.get(url, params=params).status_code == 422


# --- B4: corrections ---


def test_corrections_list_and_csv_agree(signed_in: TestClient, db: Session) -> None:
    batch = load(db, WORKBOOK).batch
    body = signed_in.get(f"/api/batches/{batch.id}/corrections").json()
    items = [(group["zone_code"], item) for group in body["groups"] for item in group["items"]]
    assert body["count"] == len(items) == sum(group["count"] for group in body["groups"])
    codes = [group["zone_code"] for group in body["groups"]]
    assert codes == [*sorted(codes[:-1]), "Whole file"]
    assert {item["rule_code"] for _, item in items} == {
        code for code in RULES if RULES[code].needs_source_fix
    } - {"R13", "R14", "R15", "R16"}
    assert all(item["what_to_do"] and item["job_no"] for _, item in items)

    response = signed_in.get(f"/api/batches/{batch.id}/corrections.csv")
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert "attachment" in response.headers["content-disposition"]
    assert response.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert [(row["Zone code"], row["Job number"], row["Rule"]) for row in rows] == [
        (code, item["job_no"], item["rule_code"]) for code, item in items
    ]
    assert "Branch" not in rows[0]


def test_corrections_name_the_branch_when_the_file_has_one(
    signed_in: TestClient, db: Session
) -> None:
    batch = load(db, SHIPMENTS).batch
    text = signed_in.get(f"/api/batches/{batch.id}/corrections.csv").content.decode("utf-8-sig")
    assert all(row["Branch"] for row in csv.DictReader(io.StringIO(text)))


def test_csv_cells_cannot_run_as_formulas(signed_in: TestClient) -> None:
    for start in ("=", "+", "-", "@"):
        assert safe_cell(f"{start}1+1") == f"'{start}1+1"
    assert safe_cell("Plain - text") == "Plain - text"
    assert safe_cell(None) == ""

    lines = SHIPMENTS.read_text().splitlines()
    cells = lines[1].split(",")
    cells[CSV_HEADINGS.index("revenue")] = "=1+1"
    content = "\n".join([lines[0], ",".join(cells)])
    response = signed_in.post(
        "/api/batches",
        files={"file": ("file.csv", content)},
        data={"mapping": json.dumps(CSV_MAPPING)},
    )
    batch_id = response.json()["batch"]["id"]
    text = signed_in.get(f"/api/batches/{batch_id}/corrections.csv").text
    assert "'=1+1" in text and ",=1+1" not in text


# --- U1: uploads ---


def test_preview_suggests_a_mapping_and_saves_nothing(signed_in: TestClient, db: Session) -> None:
    with WORKBOOK.open("rb") as file:
        body = signed_in.post("/api/batches/preview", files={"file": (WORKBOOK.name, file)}).json()
    assert body["sheets"] == ["READ ME", "Raw Data"] and body["sheet"] == "Raw Data"
    assert body["suggested_mapping"]["revenue"] == "Revenue (INR)"
    assert body["currency_is_named"] and body["suggested_date_basis"] == "shipment_date"
    assert body["rows_found"] == 201
    assert [row["row_number"] for row in body["sample_rows"]] == list(range(2, 12))
    assert not any("T00:00" in (v or "") for row in body["sample_rows"] for v in row["values"])
    assert db.scalar(select(func.count()).select_from(UploadBatch)) == 0


def test_upload_then_repeat_then_change_the_mapping(signed_in: TestClient, db: Session) -> None:
    expected = json.loads((FIXTURES / "expected_shipments.json").read_text())
    first = upload(signed_in)
    assert first.status_code == 201 and not first.json()["reused"]
    batch = first.json()["batch"]
    assert batch["rows_accepted"] == expected["rows"]["jobs"] and not batch["is_shared"]
    again = upload(signed_in)
    assert again.status_code == 200 and again.json()["reused"]
    assert again.json()["batch"]["id"] == batch["id"]

    changed = {field: column for field, column in CSV_MAPPING.items() if field != "branch"}
    other = upload(signed_in, mapping=changed).json()["batch"]
    assert other["id"] != batch["id"]
    assert "branch" in [field["name"] for field in other["unavailable_fields"]]
    assert other["unmapped_columns"] == ["branch"]
    raw = signed_in.get(f"/api/batches/{other['id']}/records", params={"view": "raw"}).json()
    assert "branch" in raw["rows"][0]["cells"]


@pytest.mark.parametrize(
    ("columns", "combined", "missing"),
    [
        ({"trade_lane": "origin"}, ["origin", "destination"], []),
        ({"origin": "origin", "destination": "destination"}, [], []),
        ({}, [], ["trade_lane", "origin", "destination"]),
    ],
    ids=["one combined column", "two columns", "neither"],
)
def test_ports_inside_a_trade_lane_column_are_combined_not_unavailable(
    signed_in: TestClient, columns: dict, combined: list, missing: list
) -> None:
    ports = {"trade_lane", "origin", "destination"}
    mapping = {field: column for field, column in CSV_MAPPING.items() if field not in ports}
    batch = upload(signed_in, mapping=mapping | columns).json()["batch"]
    assert [field["name"] for field in batch["combined_fields"]] == combined
    assert all(field["column"] == "origin" for field in batch["combined_fields"])
    assert [f["name"] for f in batch["unavailable_fields"] if f["name"] in ports] == missing


def test_the_last_confirmed_mapping_is_suggested_to_that_user_only(
    signed_in: TestClient, make_account
) -> None:
    changed = {field: column for field, column in CSV_MAPPING.items() if field != "branch"}
    assert upload(signed_in, mapping=changed).status_code == 201

    def preview(client: TestClient) -> dict:
        with SHIPMENTS.open("rb") as file:
            return client.post(
                "/api/batches/preview", files={"file": (SHIPMENTS.name, file)}
            ).json()

    assert preview(signed_in)["suggested_mapping"] == changed
    assert preview(signed_in)["uses_last_confirmed_mapping"]
    other = TestClient(signed_in.app)
    make_account("other").sign_in(other)
    assert preview(other)["suggested_mapping"] == CSV_MAPPING


def test_upload_problems_are_explained(signed_in: TestClient, db: Session) -> None:
    no_revenue = {field: column for field, column in CSV_MAPPING.items() if field != "revenue"}
    response = upload(signed_in, mapping=no_revenue)
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Map a column to Revenue."
    no_currency = {field: column for field, column in CSV_MAPPING.items() if field != "currency"}
    response = upload(signed_in, mapping=no_currency)
    assert response.json()["error"]["code"] == "currency_unconfirmed"
    confirmed = upload(signed_in, mapping=no_currency, amounts_are_inr="true")
    assert confirmed.status_code == 201
    assert confirmed.json()["batch"]["currency_source"] == "confirmed"

    def send(name: str, content: bytes) -> int:
        files = {"file": (name, content)}
        return signed_in.post("/api/batches/preview", files=files).status_code

    assert send("notes.txt", b"a,b\n1,2\n") == 415
    assert send("big.csv", b"a" * (2 * 1024 * 1024 + 1)) == 413
    not_json = {"mapping": "not json"}
    with SHIPMENTS.open("rb") as file:
        response = signed_in.post("/api/batches", files={"file": file}, data=not_json)
    assert response.status_code == 422


def test_a_failed_upload_stays_in_history_with_a_safe_message(
    client: TestClient, account: Account, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def break_down(*_: object) -> None:
        raise RuntimeError("private detail")

    account.sign_in(client)
    monkeypatch.setattr(pipeline, "count_unclean_rows", break_down)
    response = upload(client)
    assert response.status_code == 500 and "private detail" not in response.text
    (batch,) = client.get("/api/batches").json()["batches"]
    assert batch["status"] == "failed" and batch["error_message"]
    assert batch["rows_received"] is None and batch["quality_score_pct"] is None
    assert client.get(f"/api/batches/{batch['id']}/quality").status_code == 404
    assert db.scalar(select(func.count()).select_from(RawRecord)) == 0


# --- Who can see what ---

BATCH_PAGES = ("", "/quality", "/records", "/corrections", "/corrections.csv")


def test_uploads_are_private_and_the_shared_dataset_stays_the_default(
    signed_in: TestClient, db: Session, make_account
) -> None:
    shared = load(db, WORKBOOK).batch
    own = upload(signed_in).json()["batch"]["id"]
    # The same file as the shared dataset becomes a separate copy that belongs to the user.
    mapping = shared.column_mapping
    copy = upload(signed_in, WORKBOOK, mapping, sheet="Raw Data", date_basis="shipment_date")
    assert copy.status_code == 201 and copy.json()["batch"]["id"] != str(shared.id)

    other = TestClient(signed_in.app)
    make_account("other").sign_in(other)
    for page in BATCH_PAGES:
        assert signed_in.get(f"/api/batches/{own}{page}").status_code == 200
        assert other.get(f"/api/batches/{own}{page}").status_code == 404
        assert other.get(f"/api/batches/{shared.id}{page}").status_code == 200
    assert [b["id"] for b in other.get("/api/batches").json()["batches"]] == [str(shared.id)]
    assert len(signed_in.get("/api/batches").json()["batches"]) == 3
    for client in (signed_in, other):
        assert client.get("/api/auth/me").json()["default_batch_id"] == str(shared.id)


def test_no_endpoint_can_change_a_batch(client: TestClient) -> None:
    methods = {
        (m, path) for m, path in api_endpoints(client.app) if path.startswith("/api/batches")
    }
    assert {path for method, path in methods if method != "GET"} == {
        "/api/batches",
        "/api/batches/preview",
    }


def test_the_csv_download_stops_working_after_logout(signed_in: TestClient, db: Session) -> None:
    url = f"/api/batches/{load(db, WORKBOOK).batch.id}/corrections.csv"
    token = signed_in.cookies["sar_session"]
    assert signed_in.get(url).status_code == 200
    signed_in.post("/api/auth/logout")
    signed_in.cookies.set("sar_session", token)
    assert signed_in.get(url).status_code == 401
