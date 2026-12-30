"""What the access review endpoints accept and return."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, model_validator

from app.access.schemas import Name, NamedId, Note, empty_to_none

Scope = Literal["everyone", "role", "project"]


class ReviewForm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    scope: Scope
    target_id: Annotated[uuid.UUID | None, BeforeValidator(empty_to_none)] = None
    due_date: Annotated[date | None, BeforeValidator(empty_to_none)] = None

    @model_validator(mode="after")
    def target_fits_scope(self) -> Self:
        if (self.scope == "everyone") != (self.target_id is None):
            raise ValueError("Choose the role or project to review.")
        return self


class DecisionForm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["keep", "remove"]
    note: Annotated[Note | None, BeforeValidator(empty_to_none)] = None

    @model_validator(mode="after")
    def removal_needs_a_note(self) -> Self:
        if self.decision == "remove" and self.note is None:
            raise ValueError("Say why this access should go.")
        return self


class CompleteForm(BaseModel):
    """The removals the person saw and agreed to. If the list changed since, nothing happens."""

    model_config = ConfigDict(extra="forbid")

    removals: list[uuid.UUID]


class ReviewRow(BaseModel):
    id: uuid.UUID
    name: str
    scope: Scope
    scope_name: str | None
    due_date: date | None
    status: str
    created_by: str
    created_at: datetime
    completed_at: datetime | None
    items: int
    decided: int


class ReviewList(BaseModel):
    reviews: list[ReviewRow]
    roles: list[NamedId]
    projects: list[NamedId]


class ReviewItemOut(BaseModel):
    id: uuid.UUID
    user_name: str
    username: str
    is_sample: bool
    is_shared: bool
    is_mine: bool  # the signed-in user can't decide about themselves
    last_sign_in_at: datetime | None  # when the review was made
    kind: str
    target_name: str
    through_teams: str | None
    decision: str | None
    note: str | None
    decided_by: str | None
    decided_at: datetime | None
    result: str | None
    result_reason: str | None


class ReviewDetail(ReviewRow):
    lines: list[ReviewItemOut]
    can_change: bool
    can_complete: bool


class Outcome(BaseModel):
    """One line that isn't simply kept. An empty result means nobody reviewed it."""

    item_id: uuid.UUID
    user_name: str
    target_name: str
    kind: str
    result: str | None
    reason: str | None
