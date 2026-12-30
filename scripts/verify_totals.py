"""Recalculates every total from the original workbook, separately from the app.

It uses only openpyxl and the standard library, and imports nothing from backend/. If this script and the
app agree to the paisa, a mistake would have to have been made twice, in two different ways.

    python scripts/verify_totals.py                          the private workbook
    python scripts/verify_totals.py FILE.xlsx EXPECTED.json  any workbook with the same layout

Exits with 1 and names each figure that differs.
"""

import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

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


def main() -> int:
    if len(sys.argv) == 3:
        workbook, expected_path = Path(sys.argv[1]), Path(sys.argv[2])
    elif len(sys.argv) == 1:
        workbook, expected_path = next(PRIVATE.glob("*.xlsx"), None), PRIVATE / "expected_sar.json"
        if workbook is None or not expected_path.exists():
            raise SystemExit("The private workbook or its expected values are not on this machine.")
    else:
        raise SystemExit(__doc__)

    expected = json.loads(expected_path.read_text())
    actual = calculate(read_rows(workbook))
    compared = differences = 0
    for section, wanted in expected.items():
        if section in ("columns", "issues", "negative_margin"):
            continue  # labels, and counts that the backend tests check
        if match := re.fullmatch(r"filter_check_city_(\w+)_and_type_(\w+)", section):
            found = actual["_filter"](*match.groups())
        else:
            found = actual[section]
        wanted_figures, found_figures = flatten(wanted, section), flatten(found, section)
        wrong = [
            name
            for name in wanted_figures | found_figures
            if wanted_figures.get(name) != found_figures.get(name)
        ]
        compared += len(wanted_figures | found_figures)
        differences += len(wrong)
        print(f"{'DIFFERENT' if wrong else 'ok':<10}{section}: {len(wanted_figures)} figures")
        for name in wrong:
            print(f"  {name}: expected {wanted_figures.get(name)}, got {found_figures.get(name)}")
    print(f"{compared} figures compared, {differences} different")
    return 1 if differences else 0


if __name__ == "__main__":
    raise SystemExit(main())
