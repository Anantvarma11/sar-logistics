"""Recalculates every total from the original workbook, separately from the app.

It uses only openpyxl and the standard library, and imports nothing from backend/. If this script and the
app agree to the paisa, a mistake would have to have been made twice, in two different ways.

    python scripts/verify_totals.py                          the private workbook
    python scripts/verify_totals.py FILE.xlsx EXPECTED.json  any workbook with the same layout
    python scripts/verify_totals.py --api http://localhost:8000   also what the running app answers

--api signs in and compares the dashboard of the shared dataset. The username and password come from
SAR_USERNAME and SAR_PASSWORD, or are asked for. They are never command arguments, which others can see.

Exits with 1 and names each figure that differs.
"""

import argparse
import getpass
import json
import os
import re
from collections import defaultdict
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener

import openpyxl

ROOT = Path(__file__).parents[1]
PRIVATE = ROOT / "data" / "private"


def paise(value) -> int:
    """Raises if the value isn't an amount, so a surprise can't turn into a wrong total."""
    if isinstance(value, str):
        value = re.sub(r"^(INR|Rs\.?|₹)", "", value.strip()).replace(",", "").strip()
    return int((Decimal(str(value)) * 100).quantize(Decimal(1), ROUND_HALF_UP))


def read_rows(path: Path) -> list[dict]:
    sheet = openpyxl.load_workbook(path, data_only=True)["Raw Data"]
    headings, *rows = sheet.iter_rows(values_only=True)
    return [dict(zip(headings, row)) for row in rows]


def month_first_separators(rows: list[dict]) -> dict[str, bool]:
    """For each separator, whether its dates are month first. Fails if the file doesn't prove it."""
    result = {}
    texts = [r["Shipment Date"] for r in rows if isinstance(r["Shipment Date"], str)]
    for separator in {re.sub(r"\d", "", text)[0] for text in texts}:
        parts = [[int(p) for p in t.split(separator)] for t in texts if separator in t]
        day_first = any(first > 12 for first, _, _ in parts)
        month_first = any(second > 12 for _, second, _ in parts)
        if day_first == month_first:
            raise SystemExit(f'Dates written with "{separator}" prove no single order.')
        result[separator] = month_first
    return result


def to_date(value, month_first: dict[str, bool]) -> date:
    if isinstance(value, datetime):
        return value.date()
    separator = re.sub(r"\d", "", value)[0]
    first, second, year = (int(part) for part in value.split(separator))
    return date(year, first, second) if month_first[separator] else date(year, second, first)


def calculate(rows: list[dict]) -> dict:
    month_first = month_first_separators(rows)
    seen, jobs, copies, clean_rows = set(), [], [], 0
    raw_revenue = raw_gp = text_revenue = filled_gp = 0
    for row in rows:
        revenue, cost = paise(row["Revenue (INR)"]), paise(row["Cost (INR)"])
        code, city = row["Zone"].split(" - ")
        job = {
            "revenue": revenue,
            "cost": cost,
            "city": city.capitalize(),
            "zone_code": code,
            "salesperson": row["Sales Rep"] or "__unassigned__",
            "has_customer": row["Customer Name"] is not None,
            "month": to_date(row["Shipment Date"], month_first).strftime("%Y-%m"),
            "shipment_type": row["Shipment Type"],
            "trade_lane": row["Tradelane"],
        }
        revenue_is_text = isinstance(row["Revenue (INR)"], str)
        raw_revenue += 0 if revenue_is_text else revenue
        text_revenue += revenue if revenue_is_text else 0
        if row["GP (INR)"] is None:
            filled_gp += revenue - cost
        else:
            raw_gp += paise(row["GP (INR)"])
            if paise(row["GP (INR)"]) != revenue - cost:
                raise SystemExit("A supplied GP is not revenue minus cost.")

        key = tuple(row.values())
        is_copy = key in seen
        seen.add(key)
        (copies if is_copy else jobs).append(job)
        clean_rows += not (
            is_copy
            or revenue_is_text
            or isinstance(row["Shipment Date"], str)
            or city != city.capitalize()
            or None in (row["GP (INR)"], row["Sales Rep"], row["Customer Name"])
        )

    def summary(group: list[dict]) -> list[int]:
        revenue, cost = sum(j["revenue"] for j in group), sum(j["cost"] for j in group)
        return [len(group), revenue, cost, revenue - cost]

    def by(field: str) -> dict[str, list[int]]:
        groups = defaultdict(list)
        for job in jobs:
            groups[job[field]].append(job)
        return {name: summary(group) for name, group in groups.items()}

    total, removed = summary(jobs), summary(copies)
    bridge = [
        ["raw_sum", raw_revenue, raw_gp],
        ["text_revenue_parsed", text_revenue, 0],
        ["blank_gp_filled", 0, filled_gp],
        ["duplicates_removed", -removed[1], -removed[3]],
        ["cleaned", total[1], total[3]],
    ]
    if [sum(step[i] for step in bridge[:-1]) for i in (1, 2)] != bridge[-1][1:]:
        raise SystemExit("The bridge does not add up.")
    fields = ("city", "zone_code", "salesperson", "month", "shipment_type", "trade_lane")
    return {
        "total": total,
        **{field: by(field) for field in fields},
        "bridge": bridge,
        "rows": {
            "received": len(rows),
            "jobs": len(jobs),
            "duplicates": len(copies),
            "arrived_clean": clean_rows,
        },
        "exceptions": {
            "negative_margin": sum(j["revenue"] < j["cost"] for j in jobs),
            "no_salesperson": sum(j["salesperson"] == "__unassigned__" for j in jobs),
            "no_customer": sum(not j["has_customer"] for j in jobs),
        },
        "_filter": lambda city, kind: summary(
            [j for j in jobs if (j["city"], j["shipment_type"]) == (city, kind)]
        ),
    }


def flatten(value, name: str) -> dict[str, object]:
    if isinstance(value, dict):
        items = value.items()
    elif isinstance(value, list) and value and isinstance(value[0], list):
        items = ((step[0], step[1:]) for step in value)
    elif isinstance(value, list):
        labels = ("jobs", "revenue", "cost", "gp") if len(value) == 4 else ("revenue", "gp")
        items = zip(labels, value)
    else:
        return {name: value}
    return {k: v for key, item in items for k, v in flatten(item, f"{name} > {key}").items()}


def compare(section: str, wanted, found) -> tuple[int, int]:
    """Print the result, and return how many figures were compared and how many differ."""
    wanted, found = flatten(wanted, section), flatten(found, section)
    names = wanted | found
    wrong = [name for name in names if wanted.get(name) != found.get(name)]
    print(f"{'DIFFERENT' if wrong else 'ok':<10}{section}: {len(names)} figures")
    for name in wrong:
        print(f"  {name}: expected {wanted.get(name)}, got {found.get(name)}")
    return len(names), len(wrong)


class Api:
    """Signs in like a browser and reads the shared dataset."""

    def __init__(self, url: str) -> None:
        parts = urlsplit(url)
        if parts.scheme != "https" and parts.hostname not in ("localhost", "127.0.0.1"):
            raise SystemExit("Use https, so that the password is not sent in the clear.")
        self.url = f"{parts.scheme}://{parts.netloc}/api"
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))
        username = os.environ.get("SAR_USERNAME") or input("Username: ")
        password = os.environ.get("SAR_PASSWORD") or getpass.getpass("Password: ")
        user = self.call("/auth/login", {"username": username, "password": password})
        self.batch_id = user["default_batch_id"]
        if self.batch_id is None:
            raise SystemExit("The app has no shared dataset yet.")

    def call(self, path: str, body: dict | None = None):
        data = None if body is None else json.dumps(body).encode()
        request = Request(self.url + path, data, {"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=60) as response:
                return json.loads(response.read() or "null")
        except HTTPError as error:
            raise SystemExit(f"{path.split('?')[0]} answered {error.code}.") from None
        except URLError as error:
            raise SystemExit(f"Can't reach {self.url}: {error.reason}") from None

    def read(self, path: str, **filters: str) -> dict:
        return self.call(f"{path}?{urlencode({'batch_id': self.batch_id, **filters})}")


def money(row: dict) -> list[int]:
    return [row[name] for name in ("jobs", "revenue_paise", "cost_paise", "gp_paise")]


def compare_api(api: Api, actual: dict, city_and_type: list[tuple[str, str]]):
    """The dashboard against the figures this script worked out itself from the workbook."""
    found = api.read("/dashboard")

    def groups(ranking: dict) -> dict[str, list[int]]:
        rows = ranking["rows"] + ([ranking["blank"]] if ranking["blank"] else [])
        return {row["key"]: money(row) for row in rows if row["jobs"]}

    yield compare("api total", actual["total"], money(found["kpis"]))
    for section, ranking in (
        ("city", "by_zone"),
        ("salesperson", "by_salesperson"),
        ("month", "by_month"),
        ("trade_lane", "by_trade_lane"),
    ):
        yield compare(f"api {section}", actual[section], groups(found[ranking]))
    codes = {code["key"]: money(code) for zone in found["by_zone"]["rows"] for code in zone["codes"]}
    yield compare("api zone_code", actual["zone_code"], codes)
    kinds = {k: money(api.read("/dashboard", shipment_type=k)["kpis"]) for k in actual["shipment_type"]}
    yield compare("api shipment_type", actual["shipment_type"], kinds)
    for city, kind in city_and_type:
        jobs = api.read("/shipments", zone=city, shipment_type=kind)
        yield compare(f"api jobs in {city}, {kind}", actual["_filter"](city, kind), money(jobs["totals"]))
    checks = {item["key"]: item for item in found["exceptions"]}
    counts = {key: checks[key]["count"] for key in actual["exceptions"]}
    yield compare("api exceptions", actual["exceptions"], counts)
    # The workbook has none of these columns, so an answer of 0 would be wrong.
    statuses = {
        "payment days": found["kpis"]["avg_payment_days"],
        "branch": found["by_branch"],
        "unpaid": checks["unpaid_over_60_days"],
        "not invoiced": checks["delivered_no_invoice"],
    }
    yield compare(
        "api unavailable",
        dict.fromkeys(statuses, "unavailable"),
        {name: item["status"] for name, item in statuses.items()},
    )
    api.call("/auth/logout", {})


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("workbook", nargs="?", type=Path)
    parser.add_argument("expected", nargs="?", type=Path)
    parser.add_argument("--api", metavar="URL")
    args = parser.parse_args()
    if (args.workbook is None) != (args.expected is None):
        parser.error("Give both a workbook and its expected values, or neither.")
    workbook = args.workbook or next(PRIVATE.glob("*.xlsx"), None)
    expected_path = args.expected or PRIVATE / "expected_sar.json"
    if workbook is None or not expected_path.exists():
        raise SystemExit("The private workbook or its expected values are not on this machine.")

    expected = json.loads(expected_path.read_text())
    actual = calculate(read_rows(workbook))
    results, city_and_type = [], []
    for section, wanted in expected.items():
        if section in ("columns", "issues", "negative_margin"):
            continue  # labels, and counts that the backend tests check
        if match := re.fullmatch(r"filter_check_city_(\w+)_and_type_(\w+)", section):
            city_and_type.append(match.groups())
            results.append(compare(section, wanted, actual["_filter"](*match.groups())))
        else:
            results.append(compare(section, wanted, actual[section]))
    if args.api:
        results.extend(compare_api(Api(args.api), actual, city_and_type))
    compared, different = (sum(column) for column in zip(*results))
    print(f"{compared} figures compared, {different} different")
    return 1 if different else 0


if __name__ == "__main__":
    raise SystemExit(main())
