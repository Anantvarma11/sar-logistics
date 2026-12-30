"""CSV downloads that are safe to open in a spreadsheet."""

import csv
import io
from collections.abc import Iterable, Sequence


def safe_cell(value: object) -> str:
    """Stop a spreadsheet from running a value as a formula."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def to_csv(headings: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headings)
    writer.writerows([safe_cell(value) for value in row] for row in rows)
    # The mark at the start tells Excel the file is UTF-8, so that ₹ displays correctly.
    return "\ufeff" + buffer.getvalue()
