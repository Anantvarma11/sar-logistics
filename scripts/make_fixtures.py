"""Builds the fictional test files. Every name, code and amount is invented.

Each file starts as a list of clean jobs. The expected totals are added up from those clean jobs, and only
then are errors put into the file. So the expected values never depend on the cleaning code.

Run from the repository root:  backend/.venv/bin/python scripts/make_fixtures.py
The output is always byte-for-byte the same.
"""

import csv
import io
import json
import random
import re
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

FOLDER = Path(__file__).parents[1] / "data" / "fixtures"
REPS = ["Asha Example", "Ben Sample", "Chitra Test", "Dev Placeholder", "Esha Demo"]
CUSTOMERS = ["Example Traders", "Sample Foods", "Test Textiles", "Demo Motors", "Placeholder Paper"]


def rupees(paise: int) -> float:
    return paise / 100


def western(paise: int) -> str:
    return f"{paise / 100:,.2f}"


def indian(paise: int) -> str:
    whole, part = f"{paise / 100:.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([*groups, tail]) + "." + part


def total(jobs: list[dict]) -> list[int]:
    """[jobs, revenue, cost, GP]. GP counts only jobs that have both amounts."""
    both = [j for j in jobs if j["revenue"] is not None and j["cost"] is not None]
    return [
        len(jobs),
        sum(j["revenue"] or 0 for j in jobs),
        sum(j["cost"] or 0 for j in jobs),
        sum(j["revenue"] - j["cost"] for j in both),
    ]


def grouped(jobs: list[dict], key) -> dict[str, list[int]]:
    groups = defaultdict(list)
    for job in jobs:
        groups[key(job)].append(job)
    return {name: total(groups[name]) for name in sorted(groups)}


def write_json(name: str, content: dict) -> None:
    (FOLDER / name).write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n")


# --- A workbook with the same layout as the supplied one, and every kind of issue found in it ---

ZONES = {"Riverton": ["TSA01", "TSA02", "TSX"], "Hillview": ["TSB01"], "Lakeside": ["TSC01", "TSC02"]}
LANES = ["XAABC-YADEF", "XAABC-YBGHI", "XBJKL-YCMNO", "XCPQRS-YDTUV"]  # the last has a six-letter code
MISSING_NUMBERS = {5040, 5120}  # 5040's place is taken by a duplicate row


def make_workbook() -> None:
    rng = random.Random(2025)
    jobs = []
    for number in (n for n in range(5000, 5200) if n not in MISSING_NUMBERS):
        city = rng.choice(list(ZONES))
        revenue = rng.randrange(5_000_000, 90_000_000)
        lane_type = rng.choice(["FCL", "FCL", "LCL"])
        jobs.append(
            {
                "id": f"TST{number}",
                "date": date(2025, 4, 1) + timedelta(days=rng.randrange(365)),
                "code": rng.choice(ZONES[city]),
                "city": city,
                "customer": rng.choice(CUSTOMERS),
                "rep": rng.choice(REPS),
                "lane": rng.choice(LANES),
                "type": lane_type,
                "containers": rng.choice([1, 1, 2, 5]) if lane_type == "LCL" else rng.randrange(1, 20),
                "revenue": revenue,
                "cost": revenue * rng.randrange(60, 80) // 100,
            }
        )
    jobs[10]["cost"] = jobs[10]["revenue"] + 123_456  # one real loss

    # Choose which rows get which error. A row can have several, as real rows do.
    pick = lambda count: set(rng.sample(range(len(jobs)), count))  # noqa: E731
    text_revenue, text_date, wrong_case = pick(9), pick(24), pick(30)
    blank_gp, blank_rep, blank_customer = pick(5) - text_revenue, pick(7), pick(3)
    duplicated = {39, 77, 150}  # row 39 is TST5039, so its copy sits where TST5040 should be
    for index in blank_rep:
        jobs[index]["rep"] = None
    for index in blank_customer:
        jobs[index]["customer"] = None

    rows, issues = [], Counter()
    unclean = 0
    raw_revenue = raw_gp = 0
    for index, job in enumerate(jobs):
        revenue, gp = job["revenue"], job["revenue"] - job["cost"]
        found = []
        day = datetime(job["date"].year, job["date"].month, job["date"].day)
        if index in text_date:
            day = job["date"].strftime("%d-%m-%Y" if index % 2 else "%m/%d/%Y")
            found.append("R03")
            if job["date"].day <= 12 and job["date"].day != job["date"].month:
                found.append("R04")
        city = job["city"]
        if index in wrong_case:
            city = city.upper() if index % 2 else city.lower()
            found.append("R05")
        if index in text_revenue:
            found.append("R02")
        if index in blank_gp:
            found.append("R06")
        found += ["R07"] * (job["rep"] is None) + ["R08"] * (job["customer"] is None)
        found += ["R09"] * (job["lane"] == LANES[-1])
        found += ["R10"] * (job["type"] == "LCL" and job["containers"] > 1)
        styles = [f"INR {western(revenue)}", f"₹{indian(revenue)}", f"Rs. {indian(revenue)}"]
        row = [
            job["id"], day, f"{job['code']} - {city}", job["customer"], job["rep"], job["lane"],
            job["type"], job["containers"],
            styles[index % 3] if index in text_revenue else rupees(revenue),
            rupees(job["cost"]), None if index in blank_gp else rupees(gp),
        ]  # fmt: skip
        copies = 2 if index in duplicated else 1
        for copy in range(copies):
            rows.append(row)
            issues.update(found + ["R01"] * copy)
            unclean += bool(copy or set(found) - {"R04", "R09", "R10"})
            raw_revenue += 0 if index in text_revenue else revenue
            raw_gp += 0 if index in blank_gp else gp
    issues["R11"], issues["R12"] = 2, len(MISSING_NUMBERS)

    clean = total(jobs)
    copies = total([jobs[i] for i in duplicated])
    all_rows = [*jobs, *(jobs[i] for i in duplicated)]
    text_total = sum(jobs[i]["revenue"] for i in text_revenue)
    text_total += sum(jobs[i]["revenue"] for i in text_revenue & duplicated)
    filled = [jobs[i] for i in blank_gp] + [jobs[i] for i in blank_gp & duplicated]
    chosen = [j for j in jobs if j["city"] == "Riverton" and j["type"] == "FCL"]
    write_json(
        "expected_workbook.json",
        {
            "columns": ["jobs", "revenue_paise", "cost_paise", "gp_paise"],
            "total": clean,
            "city": grouped(jobs, lambda j: j["city"]),
            "zone_code": grouped(jobs, lambda j: j["code"]),
            "salesperson": grouped(jobs, lambda j: j["rep"] or "__unassigned__"),
            "month": grouped(jobs, lambda j: f"{j['date']:%Y-%m}"),
            "shipment_type": grouped(jobs, lambda j: j["type"]),
            "trade_lane": grouped(jobs, lambda j: j["lane"]),
            "bridge": [
                ["raw_sum", raw_revenue, raw_gp],
                ["text_revenue_parsed", text_total, 0],
                ["blank_gp_filled", 0, total(filled)[3]],
                ["duplicates_removed", -copies[1], -copies[3]],
                ["cleaned", clean[1], clean[3]],
            ],
            "filter_check_city_Riverton_and_type_FCL": total(chosen),
            "rows": {
                "received": len(all_rows),
                "jobs": len(jobs),
                "duplicates": len(duplicated),
                "arrived_clean": len(all_rows) - unclean,
            },
            "negative_margin": sum(j["revenue"] < j["cost"] for j in jobs),
            "issues": dict(sorted(issues.items())),
        },
    )
    save_workbook(rows)


def save_workbook(rows: list[list]) -> None:
    book = Workbook()
    book.active.title = "READ ME"
    book.active.append(["Fictional data for automated tests"])
    sheet = book.create_sheet("Raw Data")
    sheet.append(
        ["Shipment ID", "Shipment Date", "Zone", "Customer Name", "Sales Rep", "Tradelane",
         "Shipment Type", "Containers", "Revenue (INR)", "Cost (INR)", "GP (INR)"]
    )  # fmt: skip
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    # Workbooks store the time they were saved. Use a fixed time so the file never changes.
    with (
        zipfile.ZipFile(buffer) as source,
        zipfile.ZipFile(FOLDER / "workbook_fixture.xlsx", "w", zipfile.ZIP_DEFLATED) as target,
    ):
        for name in source.namelist():
            content = source.read(name)
            if name == "docProps/core.xml":
                content = re.sub(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", b"2025-01-01T00:00:00Z", content)
            entry = zipfile.ZipInfo(name, (2025, 1, 1, 0, 0, 0))
            target.writestr(entry, content, zipfile.ZIP_DEFLATED)


# --- A CSV with the layout described in the assignment: invoices, payments, statuses, currencies ---

BRANCHES = {zone: [f"{zone} {n}" for n in ("One", "Two", "Three")] for zone in ("West", "North", "South", "East")}
SEA, AIR = ["XAABC", "YADEF", "YBGHI"], ["XQA", "YQB", "YQC"]
CSV_HEADINGS = [
    "job_no", "booking_date", "branch", "zone", "salesperson", "customer", "mode", "direction",
    "origin", "destination", "revenue", "cost", "currency", "invoice_date", "payment_date", "status",
]  # fmt: skip


def make_csv() -> None:
    rng = random.Random(1500)
    jobs = []
    for number in range(160):
        zone = rng.choice(list(BRANCHES))
        mode = rng.choice(["Air", "Sea"])
        origin, destination = rng.sample(SEA if mode == "Sea" else AIR, 2)
        booked = date(2025, 7, 1) + timedelta(days=rng.randrange(92))
        invoiced = booked + timedelta(days=rng.randrange(1, 15))
        paid = invoiced + timedelta(days=rng.randrange(5, 70))
        revenue = rng.randrange(2_000_000, 40_000_000)
        status = rng.choice(["Booked", "In transit", "Delivered", "Delivered", "Cancelled"])
        jobs.append(
            {
                "job_no": f"FIC-{number:04}", "booking_date": booked,
                "branch": rng.choice(BRANCHES[zone]), "zone": zone,
                "salesperson": rng.choice(REPS), "customer": rng.choice(CUSTOMERS),
                "mode": mode, "direction": rng.choice(["Import", "Export"]),
                "origin": origin, "destination": destination,
                "revenue": revenue, "cost": revenue * rng.randrange(65, 90) // 100,
                "currency": "INR",
                "invoice_date": None if status == "Booked" else invoiced,
                "payment_date": None if status == "Booked" or rng.random() < 0.4 else paid,
                "status": status, "held": False,
            }
        )  # fmt: skip

    # What is true about these jobs. The clean list is final after this part.
    for index in (3, 50):
        jobs[index]["salesperson"] = None
    for index in (12, 13):
        jobs[index]["cost"] = jobs[index]["revenue"] + 50_000
    delivered = [i for i, j in enumerate(jobs) if j["status"] == "Delivered" and i > 100]
    for index in delivered[:3]:
        jobs[index]["invoice_date"] = jobs[index]["payment_date"] = None
    paid = [i for i, j in enumerate(jobs) if j["payment_date"] and 20 < i < 100]
    reversed_pair = paid[:2]
    for index in reversed_pair:
        jobs[index]["payment_date"] = jobs[index]["invoice_date"] - timedelta(days=3)
    foreign, no_currency, conflicting = (5, 60, 90), 61, 110
    for index in (*foreign, no_currency, conflicting):
        jobs[index]["held"] = True
    unreadable_cost, unknown_date = 70, 71
    jobs[unreadable_cost]["cost"] = None
    jobs[unknown_date]["booking_date"] = None

    # How the branches typed it. From here on only the file changes.
    lines = []
    for index, job in enumerate(jobs):
        line = {name: job[name] for name in CSV_HEADINGS}
        for name in ("booking_date", "invoice_date", "payment_date"):
            line[name] = job[name].isoformat() if job[name] else ""
        for name in ("revenue", "cost"):
            line[name] = f"{job[name] / 100:.2f}" if job[name] is not None else "TBC"
        lines.append({k: "" if v is None else v for k, v in line.items()})
    text_dates = (20, 21, 22, 23, 24, 25)
    for index, day in zip(text_dates, (date(2025, 7, 25), date(2025, 8, 30), *[None] * 4), strict=True):
        # The first two prove that "/" is day first in this file: the opposite of the workbook.
        if day:
            jobs[index]["booking_date"] = day
        lines[index]["booking_date"] = f"{jobs[index]['booking_date']:%d/%m/%Y}"
    two_ways = sum(
        jobs[i]["booking_date"].day <= 12 and jobs[i]["booking_date"].day != jobs[i]["booking_date"].month
        for i in text_dates
    )
    lines[unknown_date]["booking_date"] = "05.08.2025"  # nothing in the file explains "."
    for index in (30, 31):
        lines[index]["revenue"] = f"₹{indian(jobs[index]['revenue'])}"
    lines[32]["zone"] = lines[32]["zone"].upper()
    lines[33]["currency"] = "Rs."
    lines[34]["origin"] = "XAAB"
    for index in foreign:
        lines[index]["currency"] = "USD"
    lines[no_currency]["currency"] = ""
    lines.insert(41, dict(lines[40]))  # an exact copy
    lines.append({**lines[conflicting + 1], "revenue": "99999.00"})  # same job, other amount

    counted = [j for j in jobs if not j["held"]]
    as_of = max(j[n] for j in counted for n in ("booking_date", "invoice_date", "payment_date") if j[n])
    paid_in_order = [
        (j["payment_date"] - j["invoice_date"]).days
        for i, j in enumerate(jobs)
        if not j["held"] and j["payment_date"] and i not in reversed_pair
    ]
    write_json(
        "expected_shipments.json",
        {
            "columns": ["jobs", "revenue_paise", "cost_paise", "gp_paise"],
            "total": total(counted),
            **{
                name: grouped(counted, lambda j, n=name: j[n] or "__unassigned__")
                for name in ("zone", "branch", "salesperson", "mode", "direction")
            },
            "month": grouped(
                counted, lambda j: f"{j['booking_date']:%Y-%m}" if j["booking_date"] else "__none__"
            ),
            "rows": {
                "received": len(lines),
                "jobs": len(counted),
                "duplicates": 1,
                "held": len(jobs) - len(counted) + 1,
            },
            "issues": {
                "R01": 1, "R02": 2, "R03": len(text_dates), "R04": two_ways, "R05": 1, "R07": 2,
                "R09": 1, "R13": 2, "R15": len(foreign) + 3, "R16": len(reversed_pair),
            },
            "jobs_missing_financials": 1,
            "payment_days": {"total": sum(paid_in_order), "paid_jobs": len(paid_in_order)},
            "as_of": as_of.isoformat(),
            "exceptions": {
                "negative_margin": sum(j["cost"] is not None and j["cost"] > j["revenue"] for j in counted),
                "unpaid_over_60_days": sum(
                    bool(j["invoice_date"]) and not j["payment_date"]
                    and (as_of - j["invoice_date"]).days > 60
                    for j in counted
                ),
                "delivered_no_invoice": sum(
                    j["status"] == "Delivered" and not j["invoice_date"] for j in counted
                ),
            },
            "cancelled_jobs": sum(j["status"] == "Cancelled" for j in counted),
        },
    )  # fmt: skip
    with (FOLDER / "shipments_fixture.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, CSV_HEADINGS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(lines)


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    make_workbook()
    make_csv()
    print("Wrote", ", ".join(sorted(path.name for path in FOLDER.iterdir())))
