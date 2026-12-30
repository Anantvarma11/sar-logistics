"""Explains, step by step, how the plain total of the file becomes the clean total."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class BridgeRow:
    """One row's amounts in paise. The `raw_` values are what a spreadsheet's SUM would count."""

    row_status: str
    raw_revenue: int
    raw_cost: int
    raw_gp: int
    revenue: int | None
    cost: int | None
    gp_supplied: int | None
    gp: int | None


@dataclass(frozen=True)
class BridgeStep:
    key: str
    revenue_paise: int
    gp_paise: int
    rows: int  # how many rows this step changed


def build_bridge(rows: Iterable[BridgeRow], has_supplied_gp: bool) -> list[BridgeStep]:
    """The first and last steps are totals, and the rest are changes that add up exactly.

    The last step is summed separately from the accepted rows, so the bridge checks itself.
    """
    rows = list(rows)

    def gp_as_supplied(row: BridgeRow) -> int:
        if has_supplied_gp:
            return row.gp_supplied or 0
        return (row.revenue or 0) - (row.cost or 0)

    def raw_gp(row: BridgeRow) -> int:
        return row.raw_gp if has_supplied_gp else row.raw_revenue - row.raw_cost

    def step(key: str, change: Callable[[BridgeRow], tuple[int, int]]) -> BridgeStep:
        changes = [change(row) for row in rows]
        return BridgeStep(
            key,
            sum(revenue for revenue, _ in changes),
            sum(gp for _, gp in changes),
            sum(any(pair) for pair in changes),
        )

    def fill_blank_gp(row: BridgeRow) -> tuple[int, int]:
        blank = has_supplied_gp and row.gp_supplied is None
        return 0, (row.gp or 0) if blank else 0

    def recalculate_gp(row: BridgeRow) -> tuple[int, int]:
        blank = has_supplied_gp and row.gp_supplied is None
        return 0, 0 if blank else (row.gp or 0) - gp_as_supplied(row)

    def remove(status: str) -> Callable[[BridgeRow], tuple[int, int]]:
        return lambda row: (
            (-(row.revenue or 0), -(row.gp or 0)) if row.row_status == status else (0, 0)
        )

    start = step("raw_sum", lambda r: (r.raw_revenue, raw_gp(r)))
    changes = [
        step(
            "text_revenue_parsed",
            lambda r: ((r.revenue or 0) - r.raw_revenue, gp_as_supplied(r) - raw_gp(r)),
        ),
        step("blank_gp_filled", fill_blank_gp),
        step("gp_recalculated", recalculate_gp),
        step("duplicates_removed", remove("excluded")),
        step("held_jobs_removed", remove("held")),
    ]
    accepted = [row for row in rows if row.row_status == "accepted"]
    end = BridgeStep(
        "cleaned",
        sum(row.revenue or 0 for row in accepted),
        sum(row.gp or 0 for row in accepted),
        len(accepted),
    )
    steps = [start, *changes]
    if (sum(s.revenue_paise for s in steps), sum(s.gp_paise for s in steps)) != (
        end.revenue_paise,
        end.gp_paise,
    ):
        raise ArithmeticError("The bridge does not add up.")
    # A step that changed nothing in this file is left out.
    return [start, *(s for s in changes if s.rows), end]
