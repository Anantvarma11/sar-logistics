"""Reads an uploaded file without changing any value.

Each cell keeps its type, such as {"v": "22-02-2026", "t": "text"}, so a date typed as text can
still be told apart from a real Excel date.
"""

import io
import math
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal

import pandas as pd

from app.core.errors import AppError
from app.ingestion.mapping import suggest_mapping

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000
MAX_COLUMNS = 100
MAX_UNPACKED_BYTES = 50 * 1024 * 1024

FileType = Literal["xlsx", "csv"]
Cell = dict[str, Any]  # {"v": value, "t": "text" | "number" | "date" | "bool" | "error" | "blank"}
BLANK: Cell = {"v": None, "t": "blank"}


@dataclass(frozen=True)
class Row:
    number: int  # as seen in the file: the first row under the headings is row 2
    cells: dict[str, Cell]


@dataclass(frozen=True)
class Table:
    file_type: FileType
    sheet_name: str | None
    sheet_names: list[str]
    headings: list[str]
    rows: list[Row]
    empty_rows_skipped: int


def read_table(content: bytes, file_name: str, sheet: str | None = None) -> Table:
    if len(content) > MAX_BYTES:
        raise AppError(413, "file_too_large", "The file is larger than 2 MB.")
    file_type = detect_file_type(content, file_name)
    if file_type == "xlsx":
        sheet, sheet_names, frame = _read_excel(content, sheet)
    else:
        sheet, sheet_names, frame = None, [], _read_csv(content)
    if len(frame) - 1 > MAX_ROWS:
        raise AppError(413, "too_many_rows", f"The file has more than {MAX_ROWS:,} rows.")
    if frame.shape[1] > MAX_COLUMNS:
        raise _too_many_columns()

    records = [[to_cell(v, file_type) for v in row] for row in frame.itertuples(index=False)]
    if not records or all(cell["t"] == "blank" for cell in records[0]):
        raise AppError(422, "no_headings", "The first row must contain the column headings.")
    headings = _unique_headings(records[0])
    filled = [
        Row(number, dict(zip(headings, cells, strict=True)))
        for number, cells in enumerate(records[1:], start=2)
        if any(cell["t"] != "blank" for cell in cells)
    ]
    if not filled:
        raise AppError(422, "no_rows", "The file has headings but no rows.")
    skipped = len(records) - 1 - len(filled)
    return Table(file_type, sheet, sheet_names, headings, filled, skipped)


def detect_file_type(content: bytes, file_name: str) -> FileType:
    """Check the content as well as the name, because a name proves nothing."""
    unsupported = AppError(
        415, "unsupported_file", "Upload an Excel (.xlsx) or CSV file with matching content."
    )
    name = file_name.lower()
    if name.endswith(".xlsx"):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                unpacked = sum(item.file_size for item in archive.infolist())
                if "xl/workbook.xml" not in archive.namelist():
                    raise unsupported
        except zipfile.BadZipFile:
            raise unsupported from None
        if unpacked > MAX_UNPACKED_BYTES:
            raise AppError(413, "file_too_large", "The workbook is too large when unpacked.")
        return "xlsx"
    if name.endswith(".csv") and b"\x00" not in content:
        return "csv"
    raise unsupported


def _read_excel(content: bytes, sheet: str | None) -> tuple[str, list[str], pd.DataFrame]:
    try:
        with pd.ExcelFile(io.BytesIO(content), engine="openpyxl") as book:
            names = [str(name) for name in book.sheet_names]
            if sheet is None:
                sheet = max(names, key=lambda name: _matching_fields(book, name))
            elif sheet not in names:
                raise AppError(422, "unknown_sheet", "The workbook has no sheet with that name.")
            _refuse_wide_sheet(book.book[sheet])
            return sheet, names, _parse_sheet(book, sheet, MAX_ROWS + 2)
    except AppError:
        raise
    except Exception:
        # A damaged workbook can fail anywhere inside the reader. The cause isn't shown.
        raise AppError(422, "unreadable_file", "The workbook could not be read.") from None


def _refuse_wide_sheet(sheet: Any) -> None:
    """One value in the last column makes Pandas build 16,384 columns for every row.

    So a small file could keep the server busy for a minute. This stops at the first such row.
    """
    sheet.reset_dimensions()  # the size written in the file can be wrong
    for row in sheet.iter_rows(max_row=MAX_ROWS + 2, values_only=True):
        if any(value is not None for value in row[MAX_COLUMNS:]):
            raise _too_many_columns()


def _too_many_columns() -> AppError:
    return AppError(422, "too_many_columns", f"The file has more than {MAX_COLUMNS} columns.")


def _parse_sheet(book: pd.ExcelFile, sheet: str, rows: int) -> pd.DataFrame:
    # na_filter=False stops Pandas from turning text such as "NA" or "None" into a blank.
    return pd.read_excel(
        book, sheet_name=sheet, header=None, dtype=object, na_filter=False, nrows=rows
    )


def _matching_fields(book: pd.ExcelFile, sheet: str) -> int:
    first_row = _parse_sheet(book, sheet, 1)
    return len(suggest_mapping([str(value) for value in first_row.to_numpy().ravel()]))


def _read_csv(content: bytes) -> pd.DataFrame:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AppError(
            422, "unreadable_file", "Save the CSV with UTF-8 encoding and try again."
        ) from None
    try:
        return pd.read_csv(
            io.StringIO(text),
            header=None,
            dtype=str,
            keep_default_na=False,
            skip_blank_lines=False,
            nrows=MAX_ROWS + 2,
        )
    except (pd.errors.ParserError, pd.errors.EmptyDataError):
        raise AppError(
            422, "unreadable_file", "The CSV is empty, or a row has more values than headings."
        ) from None


def to_cell(value: Any, file_type: FileType) -> Cell:
    if value is None or (isinstance(value, str) and value == ""):
        return BLANK
    if isinstance(value, float) and math.isnan(value):
        # In a workbook this is an error cell such as #DIV/0!. In a CSV it is a short row.
        return {"v": None, "t": "error"} if file_type == "xlsx" else BLANK
    if isinstance(value, bool):
        return {"v": value, "t": "bool"}
    if isinstance(value, int | float):
        return {"v": value, "t": "number"}
    if isinstance(value, datetime | date):
        return {"v": value.isoformat(), "t": "date"}
    return {"v": str(value), "t": "text"}


def _unique_headings(cells: list[Cell]) -> list[str]:
    """Trim headings, name blank ones, and number repeats so that no column is lost."""
    headings: list[str] = []
    for position, cell in enumerate(cells, start=1):
        name = str(cell["v"]).strip() if cell["v"] is not None else ""
        name = name or f"Column {position}"
        repeat = 1
        unique = name
        while unique in headings:
            repeat += 1
            unique = f"{name} ({repeat})"
        headings.append(unique)
    return headings
