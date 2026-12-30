"""Whole files through the whole pipeline, compared with totals that were known beforehand."""

import csv
import json
import logging
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import openpyxl
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import cli, pipeline
from app.core.errors import AppError
from app.ingestion.mapping import suggest_mapping
from app.models import DataIssue, RawRecord, Shipment, UploadBatch
from app.normalization.money import is_plain_number, parse_money
from app.pipeline import ImportRequest, ImportResult, import_file
from app.reporting.bridge import BridgeRow, build_bridge
from app.validation.rules import RULES

ROOT = Path(__file__).parents[2]
FIXTURES, PRIVATE = ROOT / "data/fixtures", ROOT / "data/private"
NOW = datetime(2026, 1, 1, tzinfo=UTC)
WORKBOOK = FIXTURES / "workbook_fixture.xlsx"
SHIPMENTS = FIXTURES / "shipments_fixture.csv"
PRIVATE_WORKBOOK = next(PRIVATE.glob("*.xlsx"), None)

needs_private_workbook = pytest.mark.skipif(
    PRIVATE_WORKBOOK is None, reason="the private workbook is not on this machine"
)
workbooks = pytest.mark.parametrize(
    ("path", "expected_path"),
    [
        pytest.param(WORKBOOK, FIXTURES / "expected_workbook.json", id="fictional"),
        pytest.param(
            PRIVATE_WORKBOOK,
            PRIVATE / "expected_sar.json",
            id="private",
            marks=needs_private_workbook,
        ),
    ],
)


def load(db: Session, path: Path, **choices) -> ImportResult:
    return import_file(db, ImportRequest(path.read_bytes(), path.name, None, **choices), NOW)


def totals(db: Session, batch: UploadBatch, *conditions) -> list[int]:
    sums = [func.coalesce(func.sum(c), 0) for c in (
        Shipment.revenue_paise, Shipment.cost_paise, Shipment.gp_paise)]  # fmt: skip
    query = select(func.count(), *sums).where(
        Shipment.batch_id == batch.id, Shipment.row_status == "accepted", *conditions
    )
    return [int(value) for value in db.execute(query).one()]


def groups(db: Session, batch: UploadBatch, column, blank: str = "") -> dict[str, list[int]]:
    names = db.scalars(
        select(column)
        .where(Shipment.batch_id == batch.id, Shipment.row_status == "accepted")
        .distinct()
    ).all()
    return {n or blank: totals(db, batch, column.is_not_distinct_from(n)) for n in names}


def issue_counts(db: Session, batch: UploadBatch) -> dict[str, int]:
    """Rows affected by each rule, plus issues about the whole file."""
    query = select(DataIssue.rule_code, DataIssue.raw_record_id, DataIssue.id).where(
        DataIssue.batch_id == batch.id
    )
    return Counter(rule for rule, _ in {(rule, raw or own) for rule, raw, own in db.execute(query)})


MONTH = func.to_char(Shipment.job_date, "YYYY-MM")


@workbooks
def test_workbook_totals_match_to_the_paisa(db: Session, path: Path, expected_path: Path) -> None:
    expected = json.loads(expected_path.read_text())
    batch = load(db, path).batch
    assert totals(db, batch) == expected["total"]
    assert groups(db, batch, Shipment.city) == expected["city"]
    assert groups(db, batch, Shipment.zone_code) == expected["zone_code"]
    assert groups(db, batch, Shipment.salesperson, "__unassigned__") == expected["salesperson"]
    assert groups(db, batch, MONTH) == expected["month"]
    assert groups(db, batch, Shipment.shipment_type) == expected["shipment_type"]
    assert groups(db, batch, Shipment.trade_lane) == expected["trade_lane"]
    assert expected["rows"] == {
        "received": batch.rows_received,
        "jobs": batch.rows_accepted,
        "duplicates": batch.rows_excluded,
        "arrived_clean": batch.rows_arrived_clean,
    }


@workbooks
def test_workbook_bridge_matches_every_step(db: Session, path: Path, expected_path: Path) -> None:
    batch = load(db, path).batch
    rows = []
    for raw, job in db.execute(
        select(RawRecord, Shipment)
        .join(Shipment, Shipment.raw_record_id == RawRecord.id)
        .where(RawRecord.batch_id == batch.id)
    ):
        cells = [raw.cells[batch.column_mapping[f]] for f in ("revenue", "cost", "gp_supplied")]
        plain = [parse_money(c).paise if is_plain_number(c, "xlsx") else 0 for c in cells]
        clean = (job.revenue_paise, job.cost_paise, job.gp_supplied_paise, job.gp_paise)
        rows.append(BridgeRow(job.row_status, *plain, *clean))
    steps = [[s.key, s.revenue_paise, s.gp_paise] for s in build_bridge(rows, True)]
    assert steps == json.loads(expected_path.read_text())["bridge"]


def test_fictional_workbook_issue_counts(db: Session) -> None:
    expected = json.loads((FIXTURES / "expected_workbook.json").read_text())
    batch = load(db, WORKBOOK).batch
    assert issue_counts(db, batch) == expected["issues"]
    losses = select(func.count()).where(Shipment.gp_paise < 0, Shipment.row_status == "accepted")
    assert db.scalar(losses) == expected["negative_margin"]


@needs_private_workbook
def test_private_workbook_issue_counts_and_examples(db: Session) -> None:
    expected = json.loads((PRIVATE / "expected_sar_issues.json").read_text())
    batch = load(db, PRIVATE_WORKBOOK).batch
    assert issue_counts(db, batch) == {rule: count for rule, (count, _) in expected.items()}
    found = {rule: set() for rule in RULES}
    for issue, job_no in db.execute(
        select(DataIssue, Shipment.job_no).outerjoin(
            Shipment, Shipment.raw_record_id == DataIssue.raw_record_id
        )
    ):
        found[issue.rule_code].add(job_no or issue.raw_value)
    for rule, (_, examples) in expected.items():
        assert set(examples) <= found[rule], rule


def test_assignment_layout_imports_without_code_changes(db: Session) -> None:
    expected = json.loads((FIXTURES / "expected_shipments.json").read_text())
    batch = load(db, SHIPMENTS).batch
    assert batch.date_basis == "booking_date"
    assert totals(db, batch) == expected["total"]
    for name in ("zone", "branch", "salesperson", "mode", "direction"):
        assert groups(db, batch, getattr(Shipment, name), "__unassigned__") == expected[name], name
    assert groups(db, batch, MONTH, "__none__") == expected["month"]
    assert issue_counts(db, batch) == expected["issues"]
    assert expected["rows"] == {
        "received": batch.rows_received,
        "jobs": batch.rows_accepted,
        "duplicates": batch.rows_excluded,
        "held": batch.rows_held,
    }
    assert {"branch", "mode", "direction", "invoice_date", "payment_date", "status"} <= set(
        batch.available_fields
    )


@workbooks
def test_raw_cells_equal_the_source_file(db: Session, path: Path, expected_path: Path) -> None:
    batch = load(db, path).batch
    sheet = openpyxl.load_workbook(path, data_only=True)[batch.sheet_name]
    headings, *rows = sheet.iter_rows(values_only=True)
    saved = {r.row_number: r.cells for r in db.scalars(select(RawRecord))}
    assert list(saved) and set(saved) == set(range(2, len(rows) + 2))
    for number, row in enumerate(rows, start=2):
        for heading, value in zip(headings, row, strict=True):
            cell = saved[number][heading]
            if isinstance(value, datetime):
                assert cell == {"v": value.isoformat(), "t": "date"}
            else:
                assert cell["v"] == value


def test_raw_csv_values_equal_the_source_file(db: Session) -> None:
    load(db, SHIPMENTS)
    saved = db.scalars(select(RawRecord).order_by(RawRecord.row_number)).all()
    with SHIPMENTS.open(newline="") as file:
        rows = list(csv.DictReader(file))
    assert [{k: c["v"] or "" for k, c in r.cells.items()} for r in saved] == rows


@pytest.mark.parametrize("path", [WORKBOOK, SHIPMENTS], ids=["workbook", "csv"])
def test_no_row_disappears(db: Session, path: Path) -> None:
    batch = load(db, path).batch
    assert batch.rows_received == batch.rows_accepted + batch.rows_excluded + batch.rows_held
    for table in (RawRecord, Shipment):
        assert db.scalar(select(func.count()).select_from(table)) == batch.rows_received


def test_the_same_file_and_choices_return_the_same_batch(db: Session, make_account) -> None:
    first, second = load(db, WORKBOOK), load(db, WORKBOOK)
    assert (first.reused, second.reused) == (False, True)
    assert first.batch.id == second.batch.id
    changed = load(db, WORKBOOK, date_basis="booking_date")
    assert not changed.reused and changed.batch.id != first.batch.id
    request = ImportRequest(WORKBOOK.read_bytes(), WORKBOOK.name, make_account().user.id)
    own_copy = import_file(db, request, NOW)
    assert not own_copy.reused and own_copy.batch.id != first.batch.id
    assert import_file(db, request, NOW).batch.id == own_copy.batch.id


def test_a_failure_halfway_leaves_no_rows(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    def break_down(*_: object) -> None:
        raise RuntimeError("private detail")

    with monkeypatch.context() as patch:
        patch.setattr(pipeline, "count_unclean_rows", break_down)  # after every row was written
        with pytest.raises(RuntimeError):
            load(db, WORKBOOK)
    for table in (RawRecord, Shipment, DataIssue):
        assert db.scalar(select(func.count()).select_from(table)) == 0
    (batch,) = db.scalars(select(UploadBatch))
    assert batch.status == "failed" and "private detail" not in batch.error_message
    assert not load(db, WORKBOOK).reused


def test_currency_and_date_meaning_are_asked_for_not_assumed(db: Session) -> None:
    content = SHIPMENTS.read_text()
    renamed = content.replace("booking_date", "when", 1).replace(",currency,", ",money,", 1)
    headings = renamed.splitlines()[0].split(",")
    mapping = suggest_mapping(headings) | {"job_date": "when"}

    def attempt(**choices) -> ImportResult:
        request = ImportRequest(renamed.encode(), "file.csv", None, mapping=mapping, **choices)
        return import_file(db, request, NOW)

    with pytest.raises(AppError) as caught:
        attempt()
    assert caught.value.code == "date_basis_needed"
    with pytest.raises(AppError) as caught:
        attempt(date_basis="booking_date")
    assert caught.value.code == "currency_unconfirmed"
    assert attempt(date_basis="booking_date", amounts_are_inr=True).batch.status == "completed"


def test_logs_hold_counts_but_no_cell_values(
    db: Session, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    logging.getLogger("sar").propagate = True
    assert cli.main(["import-file", str(WORKBOOK)]) == 0
    printed = caplog.text + capsys.readouterr().out
    assert "R01 Exact duplicate row: 3" in printed
    for stage in ("read", "store_raw", "normalize", "validate", "save"):
        assert f'"stage": "{stage}"' in caplog.text
    for cells in db.scalars(select(RawRecord.cells)):
        for name in ("Customer Name", "Sales Rep", "Shipment ID"):
            assert cells[name]["v"] is None or cells[name]["v"] not in printed


@workbooks
def test_independent_script_agrees(path: Path, expected_path: Path) -> None:
    script = ROOT / "scripts/verify_totals.py"
    result = subprocess.run([sys.executable, script, path, expected_path], capture_output=True)
    assert result.returncode == 0, result.stdout.decode()
