"""What the user and role endpoints accept and return."""

import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from app.access.permissions import PERMISSIONS
from app.crm.schemas import clean_line


def known_permission(value: str) -> str:
    if value not in PERMISSIONS:
        raise ValueError("This permission doesn't exist.")
    return value


def plain_email(value: str) -> str:
    """Only the shape is checked. The app never writes to this address."""
    value = clean_line(value)
    name, at, domain = value.rpartition("@")
    if not (name and at and "." in domain.strip(".")) or " " in value:
        raise ValueError("This doesn't look like an email address.")
    return value


def empty_to_none(value: Any) -> Any:
    return None if isinstance(value, str) and not value.strip() else value


Name = Annotated[str, Field(max_length=80), AfterValidator(clean_line)]
Text = Annotated[str, Field(max_length=200)]
Email = Annotated[str, Field(max_length=200), AfterValidator(plain_email)]
# A form sends an empty text for a box that was left blank.
OptionalName = Annotated[Name | None, BeforeValidator(empty_to_none)]
OptionalEmail = Annotated[Email | None, BeforeValidator(empty_to_none)]
PermissionKey = Annotated[str, AfterValidator(known_permission)]


class RoleName(BaseModel):
    id: uuid.UUID
    name: str


class UserRow(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str
    job_title: str | None
    roles: list[RoleName]
    is_active: bool
    is_shared: bool
    is_sample: bool
    last_sign_in_at: datetime | None


class UserList(BaseModel):
    users: list[UserRow]


class HeldPermission(BaseModel):
    key: str
    area: str
    label: str
    from_roles: list[str]


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    occurred_at: datetime
    actor_label: str
    action: str
    target_type: str
    target_label: str
    details: dict[str, Any] | None


class UserDetail(UserRow):
    created_at: datetime
    must_change_password: bool
    permissions: list[HeldPermission]
    active_sessions: int
    events: list[EventOut]
    # Only for people who manage users, and never verified.
    contact_email: str | None
    can_see_email: bool
    # Why the signed-in user can't change this account, or None when they can.
    locked_because: str | None


class NewUser(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: Name
    username: Annotated[str, Field(min_length=1, max_length=64)]
    job_title: OptionalName = None
    role_ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=50)]


class UserChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: Name
    job_title: OptionalName = None
    contact_email: OptionalEmail = None


class TemporaryPassword(BaseModel):
    """Shown once. The server keeps only its hash."""

    user_id: uuid.UUID
    username: str
    password: str
    must_change: bool


class SessionsEnded(BaseModel):
    ended: int


class RoleChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_ids: Annotated[list[uuid.UUID], Field(max_length=50)]


class PermissionOut(BaseModel):
    key: str
    area: str
    label: str
    administrative: bool  # a shared account can never hold it


class RoleOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    is_system: bool
    permissions: list[str]
    users: int


class RoleList(BaseModel):
    roles: list[RoleOut]
    permissions: list[PermissionOut]


class RoleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    description: Text = ""
    permissions: Annotated[list[PermissionKey], Field(min_length=1, max_length=50)]


class PermissionChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    permissions: Annotated[list[PermissionKey], Field(min_length=1, max_length=50)]


class EffectOut(BaseModel):
    people: int
    gained: dict[str, int]
    lost: dict[str, int]
