"""The dashboard and the job list through the API, compared with totals known beforehand."""

import json
import random
import uuid
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.analytics.jobs import CountedJob
from app.analytics.metrics import (
    fill_missing_months,
    find_exceptions,
    group_jobs,
    month_before,
    payment_days,
    summarize_jobs,
)
from tests.conftest import Account
from tests.test_pipeline import (
    FIXTURES,
    PRIVATE_WORKBOOK,
    SHIPMENTS,
    WORKBOOK,
    load,
    needs_private_workbook,
    workbooks,
)

MONEY = ("jobs", "revenue_paise", "cost_paise", "gp_paise")
EVERY_FILE = pytest.mark.parametrize(
    "path",
    [
        pytest.param(WORKBOOK, id="fictional workbook"),
        pytest.param(SHIPMENTS, id="fictional csv"),
        pytest.param(PRIVATE_WORKBOOK, id="private", marks=needs_private_workbook),
    ],
)


def get(client: TestClient, path: str, batch_id, **params) -> dict:
    response = client.get(f"/api/{path}", params={"batch_id": batch_id, **params})
    assert response.status_code == 200, response.text
    return response.json()


def money(row: dict) -> list[int]:
    return [row[name] for name in MONEY]


def everyone(ranking: dict) -> list[dict]:
    return ranking["rows"] + ([ranking["blank"]] if ranking["blank"] else [])


def by_key(ranking: dict) -> dict[str, list[int]]:
    return {row["key"]: money(row) for row in everyone(ranking) if row["jobs"]}


def exceptions(dashboard: dict) -> dict[str, dict]:
    return {item["key"]: item for item in dashboard["exceptions"]}


# --- A1, A5 and A6: every figure matches ---


@workbooks
def test_every_workbook_figure_matches(
    signed_in: TestClient, db: Session, path: Path, expected_path: Path
) -> None:
    batch_id = load(db, path).batch.id
    expected = json.loads(expected_path.read_text())
    found = get(signed_in, "dashboard", batch_id)
    assert money(found["kpis"]) == expected["total"]
    assert by_key(found["by_zone"]) == expected["city"]
    codes = {c["key"]: money(c) for zone in found["by_zone"]["rows"] for c in zone["codes"]}
    assert codes == expected["zone_code"]
    assert by_key(found["by_salesperson"]) == expected["salesperson"]
    assert found["by_salesperson"]["blank"]["key"] == "__unassigned__"
    assert "__unassigned__" not in [row["key"] for row in found["by_salesperson"]["rows"]]
    assert by_key(found["by_month"]) == expected["month"]
    assert by_key(found["by_trade_lane"]) == expected["trade_lane"]
    for kind, figures in expected["shipment_type"].items():
        only = get(signed_in, "dashboard", batch_id, shipment_type=kind)
        assert money(only["kpis"]) == figures
    for name, figures in expected.items():
        if name.startswith("filter_check_city_"):
            city, kind = name.removeprefix("filter_check_city_").split("_and_type_")
            both = get(signed_in, "dashboard", batch_id, zone=city, shipment_type=kind)
            assert money(both["kpis"]) == figures


def test_every_csv_figure_matches(signed_in: TestClient, db: Session) -> None:
    expected = json.loads((FIXTURES / "expected_shipments.json").read_text())
    batch_id = load(db, SHIPMENTS).batch.id
    found = get(signed_in, "dashboard", batch_id)
    assert money(found["kpis"]) == expected["total"]
    assert found["kpis"]["jobs_missing_financials"] == expected["jobs_missing_financials"]
    for name in ("zone", "branch", "salesperson", "month"):
        assert by_key(found[f"by_{name}"]) == expected[name], name
    assert found["by_month"]["blank"]["key"] == "__none__"
    for name in ("mode", "direction"):
        for value, figures in expected[name].items():
            only = get(signed_in, "dashboard", batch_id, **{name: value})
            assert money(only["kpis"]) == figures
    days = expected["payment_days"]
    assert found["kpis"]["avg_payment_days"] == {
        "status": "available",
        "value": round(days["total"] / days["paid_jobs"], 1),
        "paid_jobs": days["paid_jobs"],
        "missing_fields": [],
    }
    assert found["as_of"] == expected["as_of"]
    counts = {key: exceptions(found)[key]["count"] for key in expected["exceptions"]}
    assert counts == expected["exceptions"]


# --- A3 and A4: filters ---


@EVERY_FILE
def test_random_filters_change_every_figure_together(
    signed_in: TestClient, db: Session, path: Path
) -> None:
    batch_id = load(db, path).batch.id
    options = get(signed_in, "dashboard", batch_id)["filters"]["options"]
    rng = random.Random(20261231)
    sizes = set()
    for _ in range(25):
        names = rng.sample(sorted(options), rng.randint(1, 3))
        chosen = {n: rng.sample(options[n], rng.randint(1, min(3, len(options[n])))) for n in names}
        found = get(signed_in, "dashboard", batch_id, **chosen)
        jobs = get(signed_in, "shipments", batch_id, **chosen)
        total = money(found["kpis"])
        sizes.add(total[0])
        assert found["filters"]["applied"] == chosen
        assert money(jobs["totals"]) == total, chosen
        for name in ("by_zone", "by_salesperson", "by_month", "by_branch", "by_trade_lane"):
            if found[name]["status"] == "available":
                rows = [money(row) for row in everyone(found[name])]
                assert [sum(column) for column in zip(*rows, strict=True)] == (
                    total if rows else []
                ), (name, chosen)
        for zone in found["by_zone"]["rows"]:
            if zone["codes"]:
                codes = [money(code) for code in zone["codes"]]
                assert [sum(column) for column in zip(*codes, strict=True)] == money(zone)
    assert len(sizes) > 10  # the filters really selected different jobs


@EVERY_FILE
def test_the_jobs_behind_a_number_add_up_to_it(
    signed_in: TestClient, db: Session, path: Path
) -> None:
    batch_id = load(db, path).batch.id
    found = get(signed_in, "dashboard", batch_id)
    for name in ("zone", "salesperson", "trade_lane", "month"):
        for row in everyone(found[f"by_{name}"])[:4]:
            jobs = get(signed_in, "shipments", batch_id, **{name: row["key"]}, page_size=100)
            assert money(jobs["totals"]) == money(row)
            if row["jobs"] <= 100:
                assert len(jobs["rows"]) == row["jobs"]
                assert sum(j["revenue_paise"] or 0 for j in jobs["rows"]) == row["revenue_paise"]
    for item in found["exceptions"]:
        if item["status"] == "checked":
            jobs = get(signed_in, "shipments", batch_id, exception=item["key"])
            assert jobs["totals"]["jobs"] == item["count"], item["key"]


def test_a_filter_without_its_column_is_refused_not_ignored(
    signed_in: TestClient, db: Session
) -> None:
    batch_id = load(db, WORKBOOK).batch.id
    found = get(signed_in, "dashboard", batch_id)
    reasons = {item["field"]: item["reason"] for item in found["filters"]["unavailable"]}
    assert reasons == {
        "branch": "The file has no branch column.",
        "mode": "The file has no mode column.",
        "direction": "The file has no direction column.",
    }
    assert not set(reasons) & set(found["filters"]["options"])
    for path in ("dashboard", "shipments"):
        for name in reasons:
            params = {"batch_id": batch_id, name: "Anything"}
            response = signed_in.get(f"/api/{path}", params=params)
            assert response.status_code == 422
            assert response.json()["error"]["code"] == "filter_unavailable"


@pytest.mark.parametrize(
    "params", [{"zones": "Riverton"}, {"month": "2025-13"}, {"month": "July"}, {"zone": ""}]
)
def test_a_mistyped_filter_is_an_error(signed_in: TestClient, db: Session, params: dict) -> None:
    batch_id = load(db, WORKBOOK).batch.id
    for path in ("dashboard", "shipments"):
        response = signed_in.get(f"/api/{path}", params={"batch_id": batch_id, **params})
        assert response.status_code == 422


def test_a_selection_without_jobs_has_no_percentages(signed_in: TestClient, db: Session) -> None:
    found = get(signed_in, "dashboard", load(db, WORKBOOK).batch.id, zone="Nowhere")
    assert money(found["kpis"]) == [0, 0, 0, 0]
    assert found["kpis"]["gp_pct"] is None
    assert found["by_zone"]["rows"] == found["by_month"]["rows"] == []


def test_the_previous_month_needs_exactly_one_selected_month(
    signed_in: TestClient, db: Session
) -> None:
    batch_id = load(db, SHIPMENTS).batch.id
    months = json.loads((FIXTURES / "expected_shipments.json").read_text())["month"]

    def change(**params) -> dict | None:
        return get(signed_in, "dashboard", batch_id, **params)["kpis"]["change_from_previous_month"]

    found = change(month="2025-08")
    assert found["month"] == "2025-07"
    assert found["jobs"] == months["2025-08"][0] - months["2025-07"][0]
    assert found["revenue_paise"] == months["2025-08"][1] - months["2025-07"][1]
    assert found["gp_paise"] == months["2025-08"][3] - months["2025-07"][3]
    assert change() is None
    assert change(month=["2025-08", "2025-09"]) is None
    assert change(month="2025-07") is None  # June is not in the file
    assert change(month="__none__") is None
    zone = change(month="2025-08", zone="East")
    both = [get(signed_in, "dashboard", batch_id, month=m, zone="East") for m in months][:2]
    assert zone["revenue_paise"] == (
        both[1]["kpis"]["revenue_paise"] - both[0]["kpis"]["revenue_paise"]
    )


# --- A2, A5, A7 and A8: what the file can't answer ---


@workbooks
def test_missing_columns_are_unavailable_and_negative_margin_is_a_real_count(
    signed_in: TestClient, db: Session, path: Path, expected_path: Path
) -> None:
    found = get(signed_in, "dashboard", load(db, path).batch.id)

    def names(item: dict) -> list[str]:
        return [field["name"] for field in item["missing_fields"]]

    days = found["kpis"]["avg_payment_days"]
    assert (days["status"], days["value"], days["paid_jobs"]) == ("unavailable", None, None)
    assert names(days) == ["invoice_date", "payment_date"]
    assert found["by_branch"]["status"] == "unavailable"
    assert found["by_branch"]["rows"] == [] and names(found["by_branch"]) == ["branch"]
    checks = exceptions(found)
    for key, needed in (
        ("unpaid_over_60_days", ["invoice_date", "payment_date"]),
        ("delivered_no_invoice", ["status", "invoice_date"]),
    ):
        assert (checks[key]["status"], checks[key]["count"]) == ("unavailable", None)
        assert names(checks[key]) == needed
        params = {"batch_id": found["batch"]["id"], "exception": key}
        assert signed_in.get("/api/shipments", params=params).status_code == 422
    expected = json.loads(expected_path.read_text()).get("negative_margin", 0)  # A7: 0 for SAR
    assert (checks["negative_margin"]["status"], checks["negative_margin"]["count"]) == (
        "checked",
        expected,
    )


# --- Who can see it, and sorting ---


def test_another_users_upload_is_not_found(
    signed_in: TestClient, db: Session, make_account
) -> None:
    from tests.test_data_hub import upload

    batch_id = upload(signed_in).json()["batch"]["id"]
    other: Account = make_account("second")
    other.sign_in(signed_in)
    for path in ("dashboard", "shipments"):
        for unknown in (batch_id, uuid.uuid4()):
            response = signed_in.get(f"/api/{path}", params={"batch_id": unknown})
            assert response.status_code == 404


@pytest.mark.parametrize("sort", ["gp_pct", "-gp_pct", "revenue_paise", "-job_date"])
def test_jobs_sort_with_unknown_values_last(signed_in: TestClient, db: Session, sort: str) -> None:
    batch_id = load(db, SHIPMENTS).batch.id
    rows = []
    for page in (1, 2):
        rows += get(signed_in, "shipments", batch_id, sort=sort, page=page, page_size=100)["rows"]
    values = [row[sort.removeprefix("-")] for row in rows]
    known = [value for value in values if value is not None]
    assert len(rows) == 155 and values[: len(known)] == known
    assert known == sorted(known, reverse=sort.startswith("-"))


# --- The calculations on their own ---


def job(revenue: int | None = 100, cost: int | None = 60, **more) -> CountedJob:
    gp = None if None in (revenue, cost) else revenue - cost
    return CountedJob(revenue_paise=revenue, cost_paise=cost, gp_paise=gp, **more)


def test_gp_percent_uses_totals_and_handles_zero_revenue() -> None:
    # 10% of 1,000 and 90% of 10 is 109 / 1,010, not the 50% that averaging would give.
    assert summarize_jobs([job(1000, 900), job(10, 1)]).gp_pct == 10.79
    assert summarize_jobs([job(0, 5)]).gp_pct is None
    assert summarize_jobs([]).gp_pct is None
    partly = summarize_jobs([job(1000, 900), job(500, None)])
    assert (partly.revenue_paise, partly.gp_paise, partly.gp_pct) == (1500, 100, 10.0)
    assert partly.jobs_missing_financials == 1


def test_payment_days_leave_out_unpaid_jobs_and_impossible_dates() -> None:
    first, second = date(2025, 8, 1), date(2025, 8, 31)
    paid = [job(invoice_date=first, payment_date=second), job(invoice_date=first)]
    assert payment_days(paid).average == 30.0
    assert payment_days([job(invoice_date=second, payment_date=first)]).average is None


def test_unpaid_starts_after_sixty_days_and_an_unreadable_date_is_not_judged() -> None:
    as_of = date(2025, 12, 1)
    sixty = job(invoice_date=date(2025, 10, 2))
    older = job(invoice_date=date(2025, 10, 1))
    unclear = job(invoice_date=date(2025, 10, 1), unreadable=frozenset({"payment_date"}))
    assert find_exceptions([sixty, older, unclear], "unpaid_over_60_days", as_of) == ([older], 1)
    delivered = job(status="Delivered")
    unread = job(status="delivered", unreadable=frozenset({"invoice_date"}))
    assert find_exceptions([delivered, unread], "delivered_no_invoice", as_of) == ([delivered], 1)


def test_a_month_without_jobs_is_shown_as_empty() -> None:
    jobs = [job(job_date=date(2025, 11, 5)), job(job_date=date(2026, 1, 5))]
    overall = summarize_jobs(jobs)
    months = fill_missing_months(group_jobs(jobs, "month", overall), overall)
    assert [(m.key, m.jobs, m.gp_pct) for m in months] == [
        ("2025-11", 1, 40.0),
        ("2025-12", 0, None),
        ("2026-01", 1, 40.0),
    ]
    assert month_before("2026-01") == "2025-12"
    far = [*jobs, job(job_date=date(1925, 1, 1))]  # a mistyped year must not add 1,200 months
    assert len(fill_missing_months(group_jobs(far, "month", overall), overall)) == 3
