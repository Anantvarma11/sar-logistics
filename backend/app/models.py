"""SQLAlchemy tables."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

Timestamp = DateTime(timezone=True)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("username = lower(username)", name="ck_users_username_lowercase"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(Text, unique=True)
    display_name: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true(), default=True)
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    password_changed_at: Mapped[datetime] = mapped_column(Timestamp)
    job_title: Mapped[str | None] = mapped_column(Text)
    contact_email: Mapped[str | None] = mapped_column(Text)  # typed in, never verified or used
    # Several people use a shared account, so it can never hold an administrative permission.
    is_shared: Mapped[bool] = mapped_column(server_default=false(), default=False)
    # A sample user is fictional and can never sign in.
    is_sample: Mapped[bool] = mapped_column(server_default=false(), default=False)
    must_change_password: Mapped[bool] = mapped_column(server_default=false(), default=False)
    last_sign_in_at: Mapped[datetime | None] = mapped_column(Timestamp)
    business_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("business_units.id"))


class Role(Base):
    """A named set of permissions. The built-in ones are created by a migration and never change."""

    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str] = mapped_column(Text)
    is_system: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(Timestamp)


class RolePermission(Base):
    __tablename__ = "role_permissions"

    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )
    permission_key: Mapped[str] = mapped_column(Text, primary_key=True)


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    # Empty when the role was given from the command line or by a migration.
    granted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    granted_at: Mapped[datetime] = mapped_column(Timestamp)


class AuditEvent(Base):
    """Something that happened. A database trigger refuses to change or delete these rows."""

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_time", text("occurred_at desc")),
        Index("ix_audit_events_actor", "actor_user_id", text("occurred_at desc")),
        Index("ix_audit_events_target", "target_type", "target_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    occurred_at: Mapped[datetime] = mapped_column(Timestamp)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    actor_label: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    target_type: Mapped[str] = mapped_column(Text)
    target_id: Mapped[uuid.UUID | None]
    target_label: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    request_id: Mapped[str | None] = mapped_column(Text)


class OrganizationProfile(Base):
    """One row of text that someone typed in. It isn't a check of the company's records."""

    __tablename__ = "organization_profile"
    __table_args__ = (CheckConstraint("id = 1", name="ck_organization_profile_one_row"),)

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    display_name: Mapped[str] = mapped_column(Text)
    legal_name: Mapped[str | None] = mapped_column(Text)
    industry: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    website: Mapped[str | None] = mapped_column(Text)
    contact_email: Mapped[str | None] = mapped_column(Text)
    contact_phone: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(Timestamp)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class BusinessUnit(Base):
    __tablename__ = "business_units"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, unique=True)
    code: Mapped[str | None] = mapped_column(Text, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true(), default=True)
    is_sample: Mapped[bool] = mapped_column(server_default=false(), default=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp)


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    business_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("business_units.id"))
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    is_active: Mapped[bool] = mapped_column(server_default=true(), default=True)
    is_sample: Mapped[bool] = mapped_column(server_default=false(), default=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp)


class TeamMember(Base):
    __tablename__ = "team_members"

    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(Timestamp)


class Project(Base):
    """A named group of datasets."""

    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true(), default=True)
    created_at: Mapped[datetime] = mapped_column(Timestamp)


class ProjectAccess(Base):
    """Lets one user, or everyone in one team, open the project's datasets."""

    __tablename__ = "project_access"
    __table_args__ = (
        CheckConstraint(
            "(user_id is null) <> (team_id is null)", name="ck_project_access_user_or_team"
        ),
        UniqueConstraint("project_id", "team_id", name="uq_project_access_team"),
        UniqueConstraint("project_id", "user_id", name="uq_project_access_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    team_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("teams.id"))
    granted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    granted_at: Mapped[datetime] = mapped_column(Timestamp)


class AccessRequest(Base):
    __tablename__ = "access_requests"
    __table_args__ = (
        CheckConstraint("kind in ('role', 'project')", name="ck_access_requests_kind"),
        CheckConstraint(
            "status in ('pending', 'in_progress', 'approved', 'rejected')",
            name="ck_access_requests_status",
        ),
        # One open request for each person and target.
        Index(
            "uq_access_requests_open",
            "requester_user_id",
            text("coalesce(role_id, project_id)"),
            unique=True,
            postgresql_where=text("status in ('pending', 'in_progress')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    requester_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(Text)
    # Empty once a custom role is deleted. The name it had when it was requested stays.
    role_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"))
    project_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projects.id"))
    target_name: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="pending", default="pending")
    handled_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decision_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    started_at: Mapped[datetime | None] = mapped_column(Timestamp)
    decided_at: Mapped[datetime | None] = mapped_column(Timestamp)


class AccessReview(Base):
    __tablename__ = "access_reviews"
    __table_args__ = (
        CheckConstraint(
            "status in ('open', 'completed', 'cancelled')", name="ck_access_reviews_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text)
    scope: Mapped[dict[str, Any]] = mapped_column(JSONB)  # what was reviewed, with its name then
    due_date: Mapped[date | None]
    status: Mapped[str] = mapped_column(Text, server_default="open", default="open")
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    completed_at: Mapped[datetime | None] = mapped_column(Timestamp)


class AccessReviewItem(Base):
    """One role or project that one user had when the review was made."""

    __tablename__ = "access_review_items"
    __table_args__ = (
        CheckConstraint("kind in ('role', 'project')", name="ck_review_items_kind"),
        CheckConstraint("decision in ('keep', 'remove')", name="ck_review_items_decision"),
        CheckConstraint(
            "result in ('kept', 'removed', 'already_gone', 'blocked')",
            name="ck_review_items_result",
        ),
        Index("ix_access_review_items_review", "review_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("access_reviews.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    last_sign_in_at: Mapped[datetime | None] = mapped_column(Timestamp)  # as it was then
    kind: Mapped[str] = mapped_column(Text)
    # Empty once a custom role is deleted. The name it had stays.
    role_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"))
    project_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projects.id"))
    target_name: Mapped[str] = mapped_column(Text)
    through_teams: Mapped[str | None] = mapped_column(Text)  # the teams that gave the project
    decision: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(Timestamp)
    result: Mapped[str | None] = mapped_column(Text)
    result_reason: Mapped[str | None] = mapped_column(Text)


class SessionLimits(Base):
    """One row. The database refuses any limit above the ones the app started with."""

    __tablename__ = "session_limits"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_session_limits_one_row"),
        CheckConstraint("idle_minutes in (15, 30, 60, 120)", name="ck_session_limits_idle"),
        CheckConstraint("total_hours in (4, 8, 12)", name="ck_session_limits_total"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    idle_minutes: Mapped[int] = mapped_column(SmallInteger)
    total_hours: Mapped[int] = mapped_column(SmallInteger)
    updated_at: Mapped[datetime | None] = mapped_column(Timestamp)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class SsoDraft(Base):
    """One row of notes for later. Nothing in the app reads it to sign anyone in."""

    __tablename__ = "sso_draft"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_sso_draft_one_row"),
        CheckConstraint("protocol in ('oidc', 'saml')", name="ck_sso_draft_protocol"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    protocol: Mapped[str | None] = mapped_column(Text)
    issuer: Mapped[str | None] = mapped_column(Text)
    client_id: Mapped[str | None] = mapped_column(Text)
    email_domain: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime | None] = mapped_column(Timestamp)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class Notice(Base):
    """Something one user is told about, inside the app only."""

    __tablename__ = "notices"
    __table_args__ = (Index("ix_notices_user", "user_id", text("created_at desc")),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    link: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    read_at: Mapped[datetime | None] = mapped_column(Timestamp)


class MutedNotice(Base):
    """A type of notice that the user switched off."""

    __tablename__ = "muted_notices"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(Text, primary_key=True)


class SupportRequest(Base):
    __tablename__ = "support_requests"
    __table_args__ = (
        CheckConstraint(
            "category in ('data', 'access', 'problem', 'suggestion')", name="ck_support_category"
        ),
        CheckConstraint("status in ('open', 'in_progress', 'resolved')", name="ck_support_status"),
        Index("ix_support_requests_requester", "requester_user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    requester_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(Text)
    related_page: Mapped[str | None] = mapped_column(Text)  # an address in this app, without data
    status: Mapped[str] = mapped_column(Text, server_default="open", default="open")
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    updated_at: Mapped[datetime] = mapped_column(Timestamp)
    resolved_at: Mapped[datetime | None] = mapped_column(Timestamp)


class SupportMessage(Base):
    __tablename__ = "support_messages"
    __table_args__ = (Index("ix_support_messages_request", "request_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("support_requests.id", ondelete="CASCADE")
    )
    author_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp)


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    last_seen_at: Mapped[datetime] = mapped_column(Timestamp)
    expires_at: Mapped[datetime] = mapped_column(Timestamp)
    revoked_at: Mapped[datetime | None] = mapped_column(Timestamp)

    user: Mapped[User] = relationship(lazy="joined", innerjoin=True)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    __table_args__ = (Index("ix_login_attempts_lookup", "username", "client_key", "attempted_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(Text)
    client_key: Mapped[str] = mapped_column(Text)
    succeeded: Mapped[bool]
    attempted_at: Mapped[datetime] = mapped_column(Timestamp)


class UploadBatch(Base):
    """One processed file. A batch never changes after processing."""

    __tablename__ = "upload_batches"
    __table_args__ = (
        CheckConstraint(
            "status in ('processing', 'completed', 'failed')", name="ck_batches_status"
        ),
        CheckConstraint(
            "date_basis in ('shipment_date', 'booking_date')", name="ck_batches_date_basis"
        ),
        # One completed copy for each file, set of choices, version and owner.
        Index(
            "uq_batches_completed_copy",
            func.coalesce(
                text("owner_user_id"), text("'00000000-0000-0000-0000-000000000000'::uuid")
            ),
            "file_sha256",
            "mapping_hash",
            "pipeline_version",
            unique=True,
            postgresql_where=text("status = 'completed'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Empty for the shared SAR dataset, which is loaded from the command line.
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    # Who can open a shared dataset. Always empty for a personal upload.
    project_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projects.id"))
    file_name: Mapped[str] = mapped_column(Text)
    file_sha256: Mapped[str] = mapped_column(CHAR(64))
    sheet_name: Mapped[str | None] = mapped_column(Text)
    # The file's own column order, which JSONB does not keep.
    headings: Mapped[list[str]] = mapped_column(ARRAY(Text))
    column_mapping: Mapped[dict[str, str]] = mapped_column(JSONB)
    mapping_hash: Mapped[str] = mapped_column(CHAR(64))
    date_basis: Mapped[str] = mapped_column(Text)
    available_fields: Mapped[list[str]] = mapped_column(ARRAY(Text))
    pipeline_version: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    error_message: Mapped[str | None] = mapped_column(Text)
    rows_received: Mapped[int | None]
    rows_accepted: Mapped[int | None]
    rows_excluded: Mapped[int | None]
    rows_held: Mapped[int | None]
    rows_arrived_clean: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    completed_at: Mapped[datetime | None] = mapped_column(Timestamp)


class RawRecord(Base):
    """A row exactly as it was in the file, saved before anything is cleaned."""

    __tablename__ = "raw_records"
    __table_args__ = (UniqueConstraint("batch_id", "row_number"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("upload_batches.id", ondelete="CASCADE"))
    row_number: Mapped[int]
    cells: Mapped[dict[str, Any]] = mapped_column(JSONB)


class Shipment(Base):
    """The clean version of one raw row. Excluded and held rows are kept too."""

    __tablename__ = "shipments"
    __table_args__ = (
        CheckConstraint(
            "row_status in ('accepted', 'excluded', 'held')", name="ck_shipments_row_status"
        ),
        CheckConstraint(
            "gp_paise is null or gp_paise = revenue_paise - cost_paise", name="ck_shipments_gp"
        ),
        Index("ix_shipments_batch_status", "batch_id", "row_status"),
        Index("ix_shipments_batch_date", "batch_id", "job_date"),
        Index("ix_shipments_batch_job", "batch_id", "job_no"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("upload_batches.id", ondelete="CASCADE"))
    raw_record_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("raw_records.id", ondelete="CASCADE"), unique=True
    )
    row_status: Mapped[str] = mapped_column(Text)
    job_no: Mapped[str | None] = mapped_column(Text)
    job_date: Mapped[date | None]
    zone: Mapped[str | None] = mapped_column(Text)
    zone_code: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(Text)
    branch: Mapped[str | None] = mapped_column(Text)
    salesperson: Mapped[str | None] = mapped_column(Text)
    customer: Mapped[str | None] = mapped_column(Text)
    trade_lane: Mapped[str | None] = mapped_column(Text)
    origin: Mapped[str | None] = mapped_column(Text)
    destination: Mapped[str | None] = mapped_column(Text)
    mode: Mapped[str | None] = mapped_column(Text)
    direction: Mapped[str | None] = mapped_column(Text)
    shipment_type: Mapped[str | None] = mapped_column(Text)
    containers: Mapped[Decimal | None] = mapped_column(Numeric)
    currency: Mapped[str | None] = mapped_column(Text)
    revenue_paise: Mapped[int | None] = mapped_column(BigInteger)
    cost_paise: Mapped[int | None] = mapped_column(BigInteger)
    gp_paise: Mapped[int | None] = mapped_column(BigInteger)
    gp_supplied_paise: Mapped[int | None] = mapped_column(BigInteger)
    invoice_date: Mapped[date | None]
    payment_date: Mapped[date | None]
    status: Mapped[str | None] = mapped_column(Text)


class DataIssue(Base):
    __tablename__ = "data_issues"
    __table_args__ = (
        CheckConstraint(
            "action in ('fixed', 'excluded', 'flagged', 'held')", name="ck_issues_action"
        ),
        Index("ix_issues_batch_rule", "batch_id", "rule_code"),
        Index("ix_issues_raw_record", "raw_record_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("upload_batches.id", ondelete="CASCADE"))
    # Empty when the issue is about the whole file.
    raw_record_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("raw_records.id", ondelete="CASCADE")
    )
    rule_code: Mapped[str] = mapped_column(Text)
    field: Mapped[str | None] = mapped_column(Text)
    raw_value: Mapped[str | None] = mapped_column(Text)
    clean_value: Mapped[str | None] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    needs_source_fix: Mapped[bool]
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))


class Enquiry(Base):
    """A sales enquiry. Every query filters by the user who created it."""

    __tablename__ = "enquiries"
    __table_args__ = (
        CheckConstraint("mode in ('Air', 'Sea')", name="ck_enquiries_mode"),
        CheckConstraint("expected_volume > 0", name="ck_enquiries_volume"),
        CheckConstraint("stage in ('New', 'Quoted', 'Won', 'Lost')", name="ck_enquiries_stage"),
        Index("ix_enquiries_user_stage_date", "created_by_user_id", "stage", "follow_up_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    owner_name: Mapped[str] = mapped_column(Text)
    customer: Mapped[str] = mapped_column(Text)
    contact: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(Text)
    origin: Mapped[str] = mapped_column(Text)
    destination: Mapped[str] = mapped_column(Text)
    expected_volume: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    volume_unit: Mapped[str] = mapped_column(Text)
    follow_up_date: Mapped[date]
    stage: Mapped[str] = mapped_column(Text, server_default="New")
    is_sample: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[datetime] = mapped_column(Timestamp)
    updated_at: Mapped[datetime] = mapped_column(Timestamp)


class EnquiryEvent(Base):
    """One stage change. The first has no `from_stage`, and rows are only ever added."""

    __tablename__ = "enquiry_events"
    __table_args__ = (Index("ix_enquiry_events_enquiry", "enquiry_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    enquiry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("enquiries.id", ondelete="CASCADE"))
    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    from_stage: Mapped[str | None] = mapped_column(Text)
    to_stage: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp)
