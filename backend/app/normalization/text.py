"""Cleans names and splits zones."""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from app.ingestion.read import Cell

# A code has digits (AB15) or is a short run of capitals (ABC). "North - East" has neither.
_CODED_ZONE = re.compile(r"([A-Za-z]+\d+|[A-Z]{2,5})\s*[-–]\s*(.+)")


def clean_text(cell: Cell) -> str | None:
    """Trim and collapse spaces. Names keep the spelling and case they were given."""
    if cell["v"] is None:
        return None
    return " ".join(str(cell["v"]).split()) or None


def is_empty(cell: Cell) -> bool:
    return cell["t"] == "blank" or (cell["t"] == "text" and not cell["v"].strip())


def parse_quantity(cell: Cell) -> Decimal | None:
    text = clean_text(cell)
    try:
        number = Decimal(text) if text and cell["t"] in ("number", "text") else None
    except InvalidOperation:
        return None
    return number if number is not None and number.is_finite() else None


@dataclass(frozen=True)
class Zone:
    name: str | None  # what zones are compared by: the city, or the zone's own name
    code: str | None = None
    city: str | None = None


def parse_zone(text: str | None) -> Zone:
    if text is None:
        return Zone(None)
    match = _CODED_ZONE.fullmatch(text)
    if match is None:
        return Zone(text.title())
    city = match[2].title()
    return Zone(city, match[1].upper(), city)


def zone_as_written(text: str) -> str:
    """The part of a zone whose case is checked."""
    match = _CODED_ZONE.fullmatch(text)
    return match[2] if match else text
