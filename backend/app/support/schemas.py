"""What the support endpoints accept and return."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.core.text import clean_line, message_of

Category = Literal["data", "access", "problem", "suggestion"]
Status = Literal["open", "in_progress", "resolved"]
Subject = Annotated[str, Field(max_length=120), AfterValidator(clean_line)]
Message = Annotated[str, Field(max_length=2000), message_of(1)]
# Only the address of the page. The part after "?" can hold a name from the data.
Page = Annotated[str, Field(max_length=100, pattern=r"^/[a-z0-9/-]*$")]


class SupportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Category
    subject: Subject
    description: Message
    related_page: Page | None = None


class MessageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: Message


class SupportRow(BaseModel):
    id: uuid.UUID
    requester_name: str
    is_mine: bool
    category: Category
    subject: str
    status: Status
    assigned_to: str | None
    created_at: datetime
    updated_at: datetime


class SupportList(BaseModel):
    sees_all: bool  # otherwise these are only the user's own
    requests: list[SupportRow]


class SupportMessageOut(BaseModel):
    id: uuid.UUID
    author_name: str
    body: str
    created_at: datetime


class SupportDetail(SupportRow):
    related_page: str | None
    resolved_at: datetime | None
    messages: list[SupportMessageOut]
    can_handle: bool  # may start and resolve it
