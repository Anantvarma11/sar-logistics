"""What the enquiry endpoints accept and return."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.crm.stages import FollowUp, Stage


def clean_line(value: str) -> str:
    """One line of text without extra spaces. Postgres can't store some control characters."""
    value = " ".join(value.split())
    if not value:
        raise ValueError("This can't be empty.")
    if not value.isprintable():
        raise ValueError("This contains characters that can't be saved.")
    return value


Line = Annotated[str, Field(max_length=120), AfterValidator(clean_line)]
Volume = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Mode = Literal["Air", "Sea"]
VolumeUnit = Literal["kg", "tonnes", "CBM", "containers"]


class EnquiryInput(BaseModel):
    """The form. It has no stage, so a stage can only change through its own endpoint."""

    model_config = ConfigDict(extra="forbid")

    customer: Line
    contact: Line
    mode: Mode
    origin: Line
    destination: Line
    expected_volume: Volume
    volume_unit: VolumeUnit
    follow_up_date: date
    owner_name: Line


class EnquiryChanges(BaseModel):
    """An edit sends only the fields it changes. None of them can be cleared."""

    model_config = ConfigDict(extra="forbid")

    customer: Line = None
    contact: Line = None
    mode: Mode = None
    origin: Line = None
    destination: Line = None
    expected_volume: Volume = None
    volume_unit: VolumeUnit = None
    follow_up_date: date = None
    owner_name: Line = None


class StageMove(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_stage: Stage  # what the user saw, so a move someone else made first is noticed
    to_stage: Stage


class EnquiryOut(BaseModel):
    id: uuid.UUID
    customer: str
    contact: str
    mode: Mode
    origin: str
    destination: str
    expected_volume: Decimal
    volume_unit: str
    follow_up_date: date
    owner_name: str
    stage: Stage
    is_sample: bool
    created_at: datetime
    updated_at: datetime
    follow_up: FollowUp | None
    next_stages: list[Stage]


class EventOut(BaseModel):
    from_stage: Stage | None
    to_stage: Stage
    changed_by: str
    created_at: datetime


class EnquiryDetail(EnquiryOut):
    history: list[EventOut]


class CrmCounts(BaseModel):
    """Always about every enquiry the user has, whatever the list is filtered to."""

    total: int
    samples: int
    follow_ups: dict[FollowUp, int]
    stages: dict[Stage, int]


class EnquiryList(BaseModel):
    today: date  # the date in India that the follow-ups were worked out with
    counts: CrmCounts
    enquiries: list[EnquiryOut]


class SamplesAdded(BaseModel):
    added: int
