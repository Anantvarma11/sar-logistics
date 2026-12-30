"""What the organization, team and project endpoints accept and return."""

import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.core.text import clean_line, message_of, plain_email

EMPTY_TO_NONE = BeforeValidator(
    lambda value: None if isinstance(value, str) and not value.strip() else value
)


def web_address(value: str) -> str:
    if not value.startswith(("https://", "http://")) or " " in value:
        raise ValueError("Start with https:// or http://")
    return value


Name = Annotated[str, Field(max_length=80), AfterValidator(clean_line)]
Line = Annotated[
    Annotated[str, Field(max_length=120), AfterValidator(clean_line)] | None, EMPTY_TO_NONE
]
Description = Annotated[Annotated[str, Field(max_length=300), message_of(1)] | None, EMPTY_TO_NONE]
Website = Annotated[
    Annotated[str, Field(max_length=200), AfterValidator(web_address)] | None, EMPTY_TO_NONE
]
Email = Annotated[
    Annotated[str, Field(max_length=200), AfterValidator(plain_email)] | None, EMPTY_TO_NONE
]
OptionalId = Annotated[uuid.UUID | None, EMPTY_TO_NONE]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileForm(Form):
    display_name: Name
    legal_name: Line = None
    industry: Line = None
    address: Description = None
    website: Website = None
    contact_email: Email = None
    contact_phone: Line = None


class ProfileOut(BaseModel):
    display_name: str
    legal_name: str | None
    industry: str | None
    address: str | None
    website: str | None
    contact_email: str | None
    contact_phone: str | None
    updated_at: datetime
    updated_by: str | None  # None until someone changes it in the app


class UnitForm(Form):
    name: Name
    code: Annotated[
        Annotated[str, Field(max_length=20), AfterValidator(clean_line)] | None, EMPTY_TO_NONE
    ] = None
    description: Description = None
    is_active: bool = True


class UnitOut(BaseModel):
    id: uuid.UUID
    name: str
    code: str | None
    description: str | None
    is_active: bool
    is_sample: bool
    teams: int
    users: int


class TeamForm(Form):
    name: Name
    description: Description = None
    business_unit_id: OptionalId = None
    owner_user_id: OptionalId = None
    is_active: bool = True


class PersonOut(BaseModel):
    id: uuid.UUID
    display_name: str
    username: str
    is_active: bool
    is_sample: bool


class NamedId(BaseModel):
    id: uuid.UUID
    name: str


class TeamOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    is_sample: bool
    unit: NamedId | None
    owner: PersonOut | None
    members: int


class TeamList(BaseModel):
    teams: list[TeamOut]
    owners: list[PersonOut]  # who can be chosen as owner. Empty without org.manage.


class Candidate(PersonOut):
    gains: list[str]  # projects this person could open only through the team


class TeamDetail(TeamOut):
    people: list[PersonOut]
    projects: list[str]  # what the team can open
    can_change_members: bool
    is_own_team: bool  # the signed-in user owns it
    candidates: list[Candidate]


class MemberForm(Form):
    user_id: uuid.UUID


class ProjectForm(Form):
    name: Name
    description: Description = None
    is_active: bool = True


class AccessForm(Form):
    """Exactly one of the two."""

    user_id: OptionalId = None
    team_id: OptionalId = None

    @model_validator(mode="after")
    def one_of_the_two(self) -> Self:
        if (self.user_id is None) == (self.team_id is None):
            raise ValueError("Choose a user or a team.")
        return self


class AccessOut(BaseModel):
    id: uuid.UUID
    kind: str  # "user" or "team"
    name: str
    detail: str  # the username, or how many members the team has
    is_active: bool
    granted_at: datetime


class DatasetOut(BaseModel):
    id: uuid.UUID
    file_name: str
    created_at: datetime


class ProjectOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    can_open: bool
    dataset_count: int
    datasets: list[DatasetOut]  # only when the signed-in user can open them
    access: list[AccessOut]


class ProjectList(BaseModel):
    projects: list[ProjectOut]
    # Who can still be given access. Empty without projects.manage.
    users: list[PersonOut]
    teams: list[NamedId]
