"""What the sign-in and security endpoints accept and return."""

import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from app.access.schemas import EventOut, NamedId, empty_to_none
from app.core.text import clean_line, message_of

IdleMinutes = Literal[15, 30, 60, 120]
TotalHours = Literal[4, 8, 12]


def issuer_address(value: str) -> str:
    value = clean_line(value)
    if not re.fullmatch(r"(https://[^\s/]+\.[^\s]+|urn:[^\s]+)", value):
        raise ValueError("Use an address that starts with https:// or urn:")
    return value


def plain_domain(value: str) -> str:
    value = clean_line(value).lower()
    if not re.fullmatch(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", value):
        raise ValueError("Write only the part after the @, such as example.com.")
    return value


def optional(check, longest: int):
    text = Annotated[str, Field(max_length=longest), check]
    return Annotated[text | None, BeforeValidator(empty_to_none)]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LimitsForm(Form):
    idle_minutes: IdleMinutes
    total_hours: TotalHours


class DraftForm(Form):
    """No field for a secret, on purpose. An unknown field is refused."""

    protocol: Annotated[Literal["oidc", "saml"] | None, BeforeValidator(empty_to_none)] = None
    issuer: optional(AfterValidator(issuer_address), 300) = None
    client_id: optional(AfterValidator(clean_line), 200) = None
    email_domain: optional(AfterValidator(plain_domain), 200) = None
    notes: optional(message_of(1), 1000) = None


class Changed(BaseModel):
    updated_at: datetime | None  # None until someone changes it
    updated_by: str | None


class LimitsOut(Changed):
    idle_minutes: int
    total_hours: int


class DraftOut(Changed):
    protocol: str | None
    issuer: str | None
    client_id: str | None
    email_domain: str | None
    notes: str | None


class SecuritySettings(BaseModel):
    limits: LimitsOut
    draft: DraftOut


class SignInUser(BaseModel):
    id: uuid.UUID
    display_name: str
    username: str
    is_active: bool
    is_shared: bool
    is_sample: bool
    last_sign_in_at: datetime | None
    active_sessions: int


class SignInFacts(BaseModel):
    """The values the server really uses, read from the same places as the checks."""

    password_sign_in: bool
    company_sign_in: bool
    shortest_password: int
    longest_password: int
    failures_allowed: int
    failure_minutes: int
    limits: LimitsOut
    users: list[SignInUser]


class HistoryPage(BaseModel):
    total: int
    page: int
    page_size: int
    recorded_since: datetime | None  # the first event of all. Nothing earlier was recorded.
    events: list[EventOut]
    people: list[NamedId]
    actions: list[str]  # the ones that happened at least once
