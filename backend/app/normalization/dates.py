"""Reads dates. A text date that could mean two days is settled by proof from the same file.

For example, 01/08/2026 alone could be 1 August or 8 January. If the file also has 03/20/2026,
which can only be month first, then every date written with "/" in it is read month first.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from app.ingestion.read import Cell

Order = Literal["day_first", "month_first"]
_NUMERIC = re.compile(r"(\d{1,2})([-/.])(\d{1,2})\2(\d{4})")
_ISO = re.compile(r"\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?)?")
_MONTH_NAME_FORMATS = ("%d-%b-%Y", "%d %b %Y", "%d-%B-%Y", "%d %B %Y")


@dataclass(frozen=True)
class DateOrders:
    """What the file proves about each separator."""

    proven: dict[str, Order]
    conflicting: frozenset[str]


@dataclass(frozen=True)
class ParsedDate:
    value: date | None
    was_typed_as_text: bool = False
    could_be_read_two_ways: bool = False
    note: str = ""


def _build(year: str, month: str, day: str) -> date | None:
    try:
        return date(int(year), int(month), int(day))
    except ValueError:
        return None


def _readings(text: str) -> tuple[str, dict[Order, date]] | None:
    """The separator and every valid reading of a numeric date."""
    match = _NUMERIC.fullmatch(text.strip())
    if match is None:
        return None
    first, separator, second, year = match.groups()
    readings: dict[Order, date] = {}
    if day_first := _build(year, second, first):
        readings["day_first"] = day_first
    if month_first := _build(year, first, second):
        readings["month_first"] = month_first
    return separator, readings


def learn_date_orders(cells: Iterable[Cell]) -> DateOrders:
    """A date with only one valid reading proves the order used with its separator."""
    seen: dict[str, set[Order]] = {}
    for cell in cells:
        parsed = _readings(cell["v"]) if cell["t"] == "text" else None
        if parsed and len(parsed[1]) == 1:
            seen.setdefault(parsed[0], set()).update(parsed[1])
    return DateOrders(
        proven={separator: next(iter(o)) for separator, o in seen.items() if len(o) == 1},
        conflicting=frozenset(separator for separator, o in seen.items() if len(o) > 1),
    )


def parse_date(cell: Cell, orders: DateOrders) -> ParsedDate:
    if cell["t"] == "date":
        return ParsedDate(datetime.fromisoformat(cell["v"]).date())
    if cell["t"] != "text":
        return ParsedDate(None, note="This is not a date.")
    text = cell["v"].strip()
    if _ISO.fullmatch(text):
        try:
            return ParsedDate(datetime.fromisoformat(text).date())
        except ValueError:
            return ParsedDate(None, note="This date does not exist.")

    parsed = _readings(text)
    if parsed is None:
        for layout in _MONTH_NAME_FORMATS:
            try:
                return ParsedDate(datetime.strptime(text, layout).date(), was_typed_as_text=True)
            except ValueError:
                continue
        return ParsedDate(None, note="This could not be read as a date.")

    separator, readings = parsed
    if not readings:
        return ParsedDate(None, note="This date does not exist.")
    if len(set(readings.values())) == 1:
        return ParsedDate(next(iter(readings.values())), was_typed_as_text=True)
    order = orders.proven.get(separator)
    if order is None:
        why = "disagree about" if separator in orders.conflicting else "do not show"
        return ParsedDate(
            None,
            could_be_read_two_ways=True,
            note=f'Other dates written with "{separator}" {why} whether the day or month is first.',
        )
    label = "day" if order == "day_first" else "month"
    return ParsedDate(
        readings[order],
        was_typed_as_text=True,
        could_be_read_two_ways=True,
        note=f'Read {label} first, because other dates written with "{separator}" in this file '
        f"can only be {label} first.",
    )
