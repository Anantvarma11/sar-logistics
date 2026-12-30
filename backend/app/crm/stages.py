"""The rules for stages and follow-ups. Nothing here touches the database."""

from datetime import date
from typing import Literal

Stage = Literal["New", "Quoted", "Won", "Lost"]
FollowUp = Literal["overdue", "today", "upcoming"]

STAGES: tuple[Stage, ...] = ("New", "Quoted", "Won", "Lost")
# Every move that exists. A stage without a next one is closed.
NEXT_STAGES: dict[Stage, tuple[Stage, ...]] = {
    "New": ("Quoted",),
    "Quoted": ("Won", "Lost"),
    "Won": (),
    "Lost": (),
}
OPEN_STAGES = tuple(stage for stage in STAGES if NEXT_STAGES[stage])


def can_move(from_stage: Stage, to_stage: Stage) -> bool:
    return to_stage in NEXT_STAGES[from_stage]


def follow_up_status(stage: Stage, follow_up_date: date, today: date) -> FollowUp | None:
    """`today` is the date in India. A won or lost enquiry needs no follow-up."""
    if stage not in OPEN_STAGES:
        return None
    if follow_up_date < today:
        return "overdue"
    return "today" if follow_up_date == today else "upcoming"
