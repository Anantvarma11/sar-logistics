import io
from datetime import datetime

import pytest
from openpyxl import Workbook

from app.core.errors import AppError
from app.ingestion import read
from app.ingestion.mapping import (
    available_fields,
    check_mapping,
    heading_currency,
    suggest_date_basis,
    suggest_mapping,
)
from app.ingestion.read import read_table

WORKBOOK_HEADINGS = [
    "Shipment ID", "Shipment Date", "Zone", "Customer Name", "Sales Rep", "Tradelane",
    "Shipment Type", "Containers", "Revenue (INR)", "Cost (INR)", "GP (INR)",
]  # fmt: skip
CSV_HEADINGS = (
    "job_no,booking_date,branch,zone,salesperson,customer,mode,direction,origin,destination,"
    "revenue,cost,currency,invoice_date,payment_date,status"
)


def workbook(sheets: dict[str, list[list]]) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def error_code(action) -> str:
    with pytest.raises(AppError) as caught:
        action()
    return caught.value.code


def test_excel_cells_keep_their_type_and_row_number() -> None:
    rows = [
        ["ID", "Date", "Note", "Amount"],
        ["A1", datetime(2025, 8, 13), "NA", 12.5],
        [None, None, None, None],
        ["A2", "13-08-2025", "  spaced ", "INR 5"],
        ["A3", None, True, "=1/0"],
    ]
    table = read_table(workbook({"Data": rows}), "file.xlsx")
    assert [row.number for row in table.rows] == [2, 4, 5]
    assert table.empty_rows_skipped == 1
    assert table.rows[0].cells == {
        "ID": {"v": "A1", "t": "text"},
        "Date": {"v": "2025-08-13T00:00:00", "t": "date"},
        "Note": {"v": "NA", "t": "text"},
        "Amount": {"v": 12.5, "t": "number"},
    }
    assert table.rows[1].cells["Date"] == {"v": "13-08-2025", "t": "text"}
    assert table.rows[1].cells["Note"]["v"] == "  spaced "
    assert table.rows[2].cells["Date"]["t"] == "blank"
    assert table.rows[2].cells["Note"] == {"v": True, "t": "bool"}


def test_excel_error_cells_are_not_mistaken_for_blanks() -> None:
    book = Workbook()
    book.active.append(["ID", "Amount"])
    book.active.append(["A1", "#DIV/0!"])
    book.active["B2"].data_type = "e"
    buffer = io.BytesIO()
    book.save(buffer)
    table = read_table(buffer.getvalue(), "file.xlsx")
    assert table.rows[0].cells["Amount"]["t"] == "error"


def test_the_sheet_with_the_best_headings_is_chosen_and_can_be_changed() -> None:
    content = workbook({"Notes": [["Read me"], ["Hello"]], "Jobs": [WORKBOOK_HEADINGS, ["J1"]]})
    assert read_table(content, "file.xlsx").sheet_name == "Jobs"
    assert read_table(content, "file.xlsx", "Notes").headings == ["Read me"]
    assert error_code(lambda: read_table(content, "file.xlsx", "Other")) == "unknown_sheet"


@pytest.mark.parametrize("start", ["", "\ufeff"])
def test_csv_values_stay_as_written(start: str) -> None:
    content = f"{start}id,code,note\n1,007,NA\n2,,\n3\n".encode()
    table = read_table(content, "file.csv")
    assert table.headings == ["id", "code", "note"]
    assert table.rows[0].cells["code"] == {"v": "007", "t": "text"}
    assert table.rows[0].cells["note"]["v"] == "NA"
    assert [row.cells["note"]["t"] for row in table.rows[1:]] == ["blank", "blank"]


def test_repeated_and_blank_headings_lose_no_column() -> None:
    table = read_table(b"a,a,,a\n1,2,3,4\n", "file.csv")
    assert table.headings == ["a", "a (2)", "Column 3", "a (3)"]
    assert [cell["v"] for cell in table.rows[0].cells.values()] == ["1", "2", "3", "4"]


@pytest.mark.parametrize(
    ("content", "name", "code"),
    [
        (b"not a workbook", "file.xlsx", "unsupported_file"),
        (workbook({"A": [["x"], [1]]}), "file.csv", "unsupported_file"),
        (b"a,b\n1,2\n", "file.txt", "unsupported_file"),
        (b"a,b\n\xff\xfe\n", "file.csv", "unreadable_file"),
        (b"a,b\n1,2,3\n", "file.csv", "unreadable_file"),
        (b"", "file.csv", "unreadable_file"),
        (b"a,b\n", "file.csv", "no_rows"),
        (b",\na,b\n", "file.csv", "no_headings"),
        (b"a\n" + b"1\n" * 5001, "file.csv", "too_many_rows"),
        (b"a" * (2 * 1024 * 1024 + 1), "file.csv", "file_too_large"),
    ],
)
def test_unusable_files_are_refused(content: bytes, name: str, code: str) -> None:
    assert error_code(lambda: read_table(content, name)) == code


def test_a_sheet_that_is_too_wide_is_refused_before_it_is_read_in_full(monkeypatch) -> None:
    """One value in the last column makes Pandas build 16,384 columns for every row."""
    book = Workbook()
    book.active.append(["Shipment ID"])
    for row in range(2, 40):
        book.active.cell(row, 16_384, 1)
    buffer = io.BytesIO()
    book.save(buffer)
    rows_read = []
    parse = read._parse_sheet
    monkeypatch.setattr(
        read, "_parse_sheet", lambda *args: rows_read.append(args[2]) or parse(*args)
    )
    assert error_code(lambda: read_table(buffer.getvalue(), "file.xlsx")) == "too_many_columns"
    assert max(rows_read) == 1


def test_empty_cells_beyond_the_limit_are_no_reason_to_refuse_a_file() -> None:
    book = Workbook()
    book.active.append(["Shipment ID"])
    book.active.append(["S-1"])
    book.active.cell(2, 150).number_format = "0.00"  # formatted, but empty
    buffer = io.BytesIO()
    book.save(buffer)
    assert read_table(buffer.getvalue(), "file.xlsx").headings == ["Shipment ID"]


def test_both_known_layouts_map_without_help() -> None:
    first = suggest_mapping(WORKBOOK_HEADINGS)
    check_mapping(first, WORKBOOK_HEADINGS)
    assert set(first.values()) == set(WORKBOOK_HEADINGS)
    assert heading_currency(first) == "INR"
    assert suggest_date_basis(first) == "shipment_date"

    headings = CSV_HEADINGS.split(",")
    second = suggest_mapping(headings)
    check_mapping(second, headings)
    assert set(second.values()) == set(headings)
    assert heading_currency(second) is None
    assert suggest_date_basis(second) == "booking_date"
    assert "trade_lane" in available_fields(second)


def test_headings_match_despite_case_spaces_and_punctuation() -> None:
    assert suggest_mapping([" SHIPMENT_id ", "revenue - INR"]) == {
        "job_no": " SHIPMENT_id ",
        "revenue": "revenue - INR",
    }


def test_mapping_problems_are_named() -> None:
    mapping = suggest_mapping(WORKBOOK_HEADINGS)
    without_revenue = {k: v for k, v in mapping.items() if k != "revenue"}
    with pytest.raises(AppError) as caught:
        check_mapping(without_revenue, WORKBOOK_HEADINGS)
    assert caught.value.message == "Map a column to Revenue."
    twice = mapping | {"branch": "Zone"}
    assert error_code(lambda: check_mapping(twice, WORKBOOK_HEADINGS)) == "column_used_twice"
    absent = mapping | {"branch": "Branch"}
    assert error_code(lambda: check_mapping(absent, WORKBOOK_HEADINGS)) == "unknown_column"
    assert error_code(lambda: check_mapping({"x": "Zone"}, WORKBOOK_HEADINGS)) == "unknown_field"
