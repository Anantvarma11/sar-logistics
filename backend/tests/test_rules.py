"""Each rule has a case that triggers it and one that doesn't."""

import pytest

from app.ingestion.mapping import heading_currency, suggest_mapping
from app.ingestion.read import Row, Table, to_cell
from app.normalization.jobs import CleanFile, normalize
from app.reporting.bridge import BridgeRow, build_bridge
from app.validation.checks import run_checks

GOOD = {
    "Shipment ID": "T1", "Shipment Date": "2025-08-13", "Zone": "TSA01 - Riverton",
    "Customer Name": "Example Traders", "Sales Rep": "Asha Example", "Tradelane": "XAABC-YADEF",
    "Shipment Type": "FCL", "Containers": 4, "Revenue (INR)": 1000.0, "Cost (INR)": 700.0,
    "GP (INR)": 300.0, "currency": "INR", "invoice_date": "2025-08-20",
    "payment_date": "2025-09-01",
}  # fmt: skip


def clean(*changes: dict) -> CleanFile:
    """Run the real stages on copies of a good row with these changes."""
    rows = [
        Row(number, {name: to_cell(value, "xlsx") for name, value in (GOOD | change).items()})
        for number, change in enumerate(changes, start=2)
    ]
    table = Table("xlsx", "Data", ["Data"], list(GOOD), rows, 0)
    mapping = suggest_mapping(table.headings)
    result = normalize(table, mapping, heading_currency(mapping) or "INR")
    run_checks(table, mapping, result)
    return result


def rules(*changes: dict) -> list[str]:
    return sorted(issue.rule_code for issue in clean(*changes).issues)


def numbered(count: int, *skip: int) -> list[dict]:
    return [{"Shipment ID": f"T{n:03}"} for n in range(1, count + 1) if n not in skip]


def test_a_good_row_has_no_issues() -> None:
    assert rules({}) == []


@pytest.mark.parametrize(
    ("expected", "change"),
    [
        (["R02"], {"Revenue (INR)": "INR 1,000.00"}),
        (["R02"], {"Cost (INR)": "700"}),
        (["R03"], {"Shipment Date": "13-08-2025"}),
        (["R05"], {"Zone": "TSA01 - RIVERTON"}),
        (["R06"], {"GP (INR)": None}),
        (["R07"], {"Sales Rep": "  "}),
        (["R08"], {"Customer Name": None}),
        (["R09"], {"Tradelane": "XAABCD-YADEF"}),
        (["R10"], {"Shipment Type": "LCL"}),
        ([], {"Shipment Type": "LCL", "Containers": 1}),
        (["R14"], {"GP (INR)": 298.99}),
        ([], {"GP (INR)": 299.0}),  # exactly one rupee is within the tolerance
        (["R15"], {"Shipment Date": "31-02-2026"}),
        (["R15"], {"Zone": None}),
        (["R16"], {"payment_date": "2025-08-19"}),
        ([], {"payment_date": "2025-08-20"}),
        ([], {"payment_date": None}),
    ],
)
def test_single_row_rules(expected: list[str], change: dict) -> None:
    assert rules(change) == expected


def test_r01_keeps_the_first_copy_and_needs_every_column_to_match() -> None:
    result = clean({}, {}, {})
    assert [job.row_status for job in result.jobs] == ["accepted", "excluded", "excluded"]
    assert [i.rule_code for i in result.issues] == ["R01", "R01"]
    assert "R01" not in rules({}, {"Containers": 5})


def test_r04_needs_proof_and_says_how_the_date_was_read() -> None:
    result = clean(
        {"Shipment ID": "T1", "Shipment Date": "08/05/2025"},
        {"Shipment ID": "T2", "Shipment Date": "05/18/2025"},
    )
    issue = next(i for i in result.issues if i.rule_code == "R04")
    assert (issue.raw_value, issue.clean_value) == ("08/05/2025", "2025-08-05")
    assert "month first" in issue.final_reason
    unproven = clean({"Shipment Date": "08/05/2025"})
    assert [i.rule_code for i in unproven.issues] == ["R15"]
    assert unproven.jobs[0].job_date is None
    assert unproven.jobs[0].row_status == "accepted"


def test_r11_reports_the_codes_and_never_merges_them() -> None:
    result = clean(
        {"Shipment ID": "A"}, {"Shipment ID": "B", "Zone": "TSX - Riverton"},
        {"Shipment ID": "C", "Zone": "TSB01 - Hillview"},
    )  # fmt: skip
    (issue,) = result.issues
    assert issue.rule_code == "R11" and issue.row_number is None
    assert issue.details == {"city": "Riverton", "zone_codes": ["TSA01", "TSX"]}
    assert [job.zone_code for job in result.jobs] == ["TSA01", "TSX", "TSB01"]


# The first planning summary missed gaps in the ID sequence, long port codes and LCL containers.
def test_r12_names_missing_numbers_and_a_duplicate_in_their_place() -> None:
    rows = numbered(30, 10, 20)
    rows.insert(9, rows[8])  # T009 again, where T010 should be
    result = clean(*rows)
    gaps = [i.details for i in result.issues if i.rule_code == "R12"]
    assert gaps == [
        {"missing_job_no": "T010", "duplicate_in_its_place": True},
        {"missing_job_no": "T020", "duplicate_in_its_place": False},
    ]
    assert "R12" not in rules(*numbered(30))
    assert "R12" not in rules({"Shipment ID": "T1"}, {"Shipment ID": "T900"})


def test_r13_holds_every_copy() -> None:
    result = clean({}, {"Cost (INR)": 600.0, "GP (INR)": 400.0}, {"Shipment ID": "T2"})
    assert [job.row_status for job in result.jobs] == ["held", "held", "accepted"]
    assert [i.rule_code for i in result.issues] == ["R13", "R13"]


def test_r15_keeps_an_unreadable_amount_empty_and_leaves_gp_empty() -> None:
    result = clean({"Cost (INR)": "TBC", "GP (INR)": None})
    (job,) = result.jobs
    assert (job.revenue_paise, job.cost_paise, job.gp_paise) == (100000, None, None)
    assert job.row_status == "accepted"
    assert [i.rule_code for i in result.issues] == ["R15"]


@pytest.mark.parametrize(
    ("change", "currency"),
    [({"currency": "USD"}, "USD"), ({"Revenue (INR)": "USD 1,000"}, "USD"),
     ({"currency": None}, None), ({"currency": "XYZ"}, "XYZ")],
)  # fmt: skip
def test_r15_holds_jobs_that_are_not_clearly_in_inr(change: dict, currency: str | None) -> None:
    (job,) = clean(change).jobs
    assert job.row_status == "held"
    assert job.currency == currency
    assert job.revenue_paise == 100000  # the original amount is kept
    assert "R15" in rules(change)


@pytest.mark.parametrize("name", ["INR", "inr", "Rs.", "₹"])
def test_every_way_of_writing_rupees_is_accepted(name: str) -> None:
    assert rules({"currency": name}) == []


def bridge_row(status: str, raw: tuple, clean_values: tuple) -> BridgeRow:
    return BridgeRow(status, *raw, *clean_values)


def test_bridge_adds_up_with_every_kind_of_change() -> None:
    rows = [
        bridge_row("accepted", (1000, 700, 300), (1000, 700, 300, 300)),
        bridge_row("accepted", (0, 700, 300), (1000, 700, 300, 300)),  # revenue was text
        bridge_row("accepted", (1000, 700, 0), (1000, 700, None, 300)),  # GP was blank
        bridge_row("accepted", (1000, 700, 900), (1000, 700, 900, 300)),  # GP was wrong
        bridge_row("accepted", (1000, 0, 300), (1000, None, 300, None)),  # cost is unknown
        bridge_row("excluded", (1000, 700, 300), (1000, 700, 300, 300)),
        bridge_row("held", (500, 300, 200), (500, 300, 200, 200)),
    ]
    steps = {s.key: (s.revenue_paise, s.gp_paise, s.rows) for s in build_bridge(rows, True)}
    assert steps == {
        "raw_sum": (5500, 2300, 7),
        "text_revenue_parsed": (1000, 0, 1),
        "blank_gp_filled": (0, 300, 1),
        "gp_recalculated": (0, -900, 2),
        "duplicates_removed": (-1000, -300, 1),
        "held_jobs_removed": (-500, -200, 1),
        "cleaned": (5000, 1200, 5),
    }


def test_bridge_without_a_gp_column_starts_from_revenue_minus_cost() -> None:
    rows = [bridge_row("accepted", (0, 700, 0), (1000, 700, None, 300))]
    steps = [(s.key, s.revenue_paise, s.gp_paise) for s in build_bridge(rows, False)]
    assert steps == [
        ("raw_sum", 0, -700),
        ("text_revenue_parsed", 1000, 1000),
        ("cleaned", 1000, 300),
    ]
