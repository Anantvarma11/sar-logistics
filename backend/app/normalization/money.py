"""Turns an amount into whole paise, without float arithmetic and without ever guessing."""

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.ingestion.mapping import CURRENCY_CODES
from app.ingestion.read import Cell, FileType

RUPEE_NAMES = {"INR", "RS", "₹"}
SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP"}

_CURRENCY = r"(?P<{0}>[A-Za-z]{{2,3}}\.?|[₹$€£])"
_AMOUNT = re.compile(
    rf"(?P<minus>[-−])?\s*(?:{_CURRENCY.format('before')})?\s*(?P<minus2>[-−])?\s*"
    r"(?P<number>\d+(?:\.\d+)?"  # 123456.78
    r"|\d{1,3}(?:,\d{3})+(?:\.\d+)?"  # 123,456.78
    r"|\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?)"  # 1,23,456.78
    rf"\s*(?:{_CURRENCY.format('after')})?"
)
_PLAIN_NUMBER = re.compile(r"-?\d+(\.\d+)?")
LARGEST_PAISE = 10**15  # far above any real job, and well inside a database bigint


@dataclass(frozen=True)
class Money:
    paise: int | None
    currency: str | None = None  # only when the value itself names one


def to_paise(amount: Decimal) -> int | None:
    paise = (amount * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return int(paise) if abs(paise) <= LARGEST_PAISE else None


def parse_money(cell: Cell) -> Money:
    """`paise` is None when the value can't be read. It is never replaced with 0."""
    if cell["t"] == "number":
        amount = Decimal(str(cell["v"]))
        return Money(to_paise(amount) if amount.is_finite() else None)
    if cell["t"] != "text":
        return Money(None)

    text = cell["v"].strip()
    in_brackets = text.startswith("(") and text.endswith(")")
    match = _AMOUNT.fullmatch(text[1:-1].strip() if in_brackets else text)
    if match is None or (match["before"] and match["after"]):
        return Money(None)
    name = match["before"] or match["after"]
    currency = currency_code(name) if name else None
    signs = [bool(match["minus"]), bool(match["minus2"]), in_brackets]
    if (name and currency is None) or sum(signs) > 1:
        return Money(None)
    amount = Decimal(match["number"].replace(",", ""))
    return Money(to_paise(-amount if any(signs) else amount), currency)


def currency_code(name: str) -> str | None:
    """INR for any way of writing rupees, another known code, or None when it isn't a currency."""
    name = name.strip().rstrip(".").upper()
    if name in RUPEE_NAMES:
        return "INR"
    if name in SYMBOLS:
        return SYMBOLS[name]
    return name if name in CURRENCY_CODES else None


def is_plain_number(cell: Cell, file_type: FileType) -> bool:
    """Whether a spreadsheet's own SUM would count this cell. Everything in a CSV is text."""
    if cell["t"] == "number":
        return True
    return file_type == "csv" and cell["t"] == "text" and bool(_PLAIN_NUMBER.fullmatch(cell["v"]))
