from datetime import date
from decimal import Decimal

import pytest

from app.normalization.dates import learn_date_orders, parse_date
from app.normalization.money import Money, is_plain_number, parse_money
from app.normalization.text import Zone, clean_text, parse_quantity, parse_zone


def text(value: str) -> dict:
    return {"v": value, "t": "text"}


def number(value: float) -> dict:
    return {"v": value, "t": "number"}


BLANK = {"v": None, "t": "blank"}


@pytest.mark.parametrize(
    ("value", "paise", "currency"),
    [
        ("INR 123,456.78", 12345678, "INR"),
        ("₹1,23,45,678.90", 1234567890, "INR"),
        ("Rs. 1,000", 100000, "INR"),
        ("rs 1000.5", 100050, "INR"),
        ("1,000.50 INR", 100050, "INR"),
        ("(1,000.50)", -100050, None),
        ("-₹500", -50000, "INR"),
        ("₹ -500", -50000, "INR"),
        ("  42  ", 4200, None),
        ("USD 100", 10000, "USD"),
        ("$100", 10000, "USD"),
        ("0", 0, None),
    ],
)
def test_amounts_written_as_text(value: str, paise: int, currency: str | None) -> None:
    assert parse_money(text(value)) == Money(paise, currency)


@pytest.mark.parametrize(
    "value",
    ["", "   ", "TBC", "TBC 100", "1,00", "1,2345", "12,34", "1.2.3", "10%", "1e5", "(-5)", "--5",
     "INR 5 INR", "5,000,00", "9" * 20],
)  # fmt: skip
def test_unreadable_amounts_are_never_zero(value: str) -> None:
    assert parse_money(text(value)).paise is None


def test_blank_error_and_true_are_not_amounts() -> None:
    for cell in (BLANK, {"v": None, "t": "error"}, {"v": True, "t": "bool"}):
        assert parse_money(cell).paise is None


@pytest.mark.parametrize(
    ("value", "paise"),
    [(0.005, 1), (0.015, 2), (1.005, 101), (2.675, 268), (-0.005, -1), (0.0049, 0),
     (123456.78, 12345678), (0.1 + 0.2, 30), (7, 700)],
)  # fmt: skip
def test_half_a_paisa_rounds_up_without_float_errors(value: float, paise: int) -> None:
    assert parse_money(number(value)).paise == paise


def test_what_a_plain_spreadsheet_sum_would_count() -> None:
    assert is_plain_number(number(5), "xlsx")
    assert not is_plain_number(text("5"), "xlsx")
    assert is_plain_number(text("-5.25"), "csv")
    assert not is_plain_number(text("5,000"), "csv")


# The first planning script read every slash date day first. That turned 8 January into 1 August.
def test_a_slash_date_follows_the_proof_in_its_file() -> None:
    orders = learn_date_orders([text("01/08/2026"), text("03/20/2026")])
    parsed = parse_date(text("01/08/2026"), orders)
    assert parsed.value == date(2026, 1, 8)
    assert parsed.could_be_read_two_ways


def test_each_separator_is_proven_on_its_own() -> None:
    orders = learn_date_orders([text("22-02-2026"), text("03/20/2026")])
    assert parse_date(text("06-05-2025"), orders).value == date(2025, 5, 6)
    assert parse_date(text("06/05/2025"), orders).value == date(2025, 6, 5)
    assert parse_date(text("06.05.2025"), orders).value is None


def test_conflicting_proof_leaves_ambiguous_dates_unresolved() -> None:
    orders = learn_date_orders([text("22/02/2026"), text("03/20/2026")])
    parsed = parse_date(text("01/08/2026"), orders)
    assert parsed.value is None and parsed.could_be_read_two_ways
    assert "disagree" in parsed.note
    assert parse_date(text("22/02/2026"), orders).value == date(2026, 2, 22)


def test_no_proof_leaves_ambiguous_dates_unresolved() -> None:
    orders = learn_date_orders([text("01/08/2026"), text("31-02-2026")])
    parsed = parse_date(text("01/08/2026"), orders)
    assert parsed.value is None and parsed.could_be_read_two_ways


def test_clear_dates_need_no_proof() -> None:
    orders = learn_date_orders([])
    excel = {"v": "2025-08-13T00:00:00", "t": "date"}
    assert parse_date(excel, orders).value == date(2025, 8, 13)
    assert not parse_date(excel, orders).was_typed_as_text
    assert not parse_date(text("2025-08-13"), orders).was_typed_as_text
    same_either_way = parse_date(text("05/05/2025"), orders)
    assert same_either_way.value == date(2025, 5, 5)
    assert not same_either_way.could_be_read_two_ways
    assert parse_date(text("13 Aug 2025"), orders).value == date(2025, 8, 13)


@pytest.mark.parametrize("value", ["31-02-2026", "2026-02-31", "13/13/2025", "soon", "1/2/25"])
def test_invalid_dates_are_never_guessed(value: str) -> None:
    orders = learn_date_orders([text("22-02-2026"), text("03/20/2026")])
    assert parse_date(text(value), orders).value is None
    assert parse_date(number(45000), orders).value is None


@pytest.mark.parametrize(
    ("value", "zone"),
    [
        ("TSA15 - riverton", Zone("Riverton", "TSA15", "Riverton")),
        ("TSA02 - RIVERTON", Zone("Riverton", "TSA02", "Riverton")),
        ("TSX - Riverton", Zone("Riverton", "TSX", "Riverton")),
        ("tsa15-New Town", Zone("New Town", "TSA15", "New Town")),
        ("West", Zone("West")),
        ("NORTH", Zone("North")),
        ("North - East", Zone("North - East")),
        (None, Zone(None)),
    ],
)
def test_zones(value: str | None, zone: Zone) -> None:
    assert parse_zone(value) == zone


def test_text_and_quantities() -> None:
    assert clean_text(text("  A.  Example\t Ltd ")) == "A. Example Ltd"
    assert clean_text(text("   ")) is None
    assert clean_text(number(12)) == "12"
    assert parse_quantity(number(8)) == Decimal(8)
    assert parse_quantity(text("many")) is None
