"""access reviews, session limits, the SSO draft and notices"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

now = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "access_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("scope", JSONB(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.Text(), server_default="open", nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.Column("completed_at", now, nullable=True),
        sa.CheckConstraint(
            "status in ('open', 'completed', 'cancelled')", name="ck_access_reviews_status"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "access_review_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("last_sign_in_at", now, nullable=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("target_name", sa.Text(), nullable=False),
        sa.Column("through_teams", sa.Text(), nullable=True),
        sa.Column("decision", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("decided_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("decided_at", now, nullable=True),
        sa.Column("result", sa.Text(), nullable=True),
        sa.Column("result_reason", sa.Text(), nullable=True),
        sa.CheckConstraint("kind in ('role', 'project')", name="ck_review_items_kind"),
        sa.CheckConstraint("decision in ('keep', 'remove')", name="ck_review_items_decision"),
        sa.CheckConstraint(
            "result in ('kept', 'removed', 'already_gone', 'blocked')",
            name="ck_review_items_result",
        ),
        sa.ForeignKeyConstraint(["decided_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["review_id"], ["access_reviews.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_access_review_items_review", "access_review_items", ["review_id"])
    # The limits the app had before they could be changed. They are also the highest ones allowed.
    limits = op.create_table(
        "session_limits",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("idle_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("total_hours", sa.SmallInteger(), nullable=False),
        sa.Column("updated_at", now, nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_session_limits_one_row"),
        sa.CheckConstraint("idle_minutes in (15, 30, 60, 120)", name="ck_session_limits_idle"),
        sa.CheckConstraint("total_hours in (4, 8, 12)", name="ck_session_limits_total"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.bulk_insert(limits, [{"id": 1, "idle_minutes": 120, "total_hours": 12}])
    draft = op.create_table(
        "sso_draft",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("protocol", sa.Text(), nullable=True),
        sa.Column("issuer", sa.Text(), nullable=True),
        sa.Column("client_id", sa.Text(), nullable=True),
        sa.Column("email_domain", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("updated_at", now, nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_sso_draft_one_row"),
        sa.CheckConstraint("protocol in ('oidc', 'saml')", name="ck_sso_draft_protocol"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.bulk_insert(draft, [{"id": 1}])
    op.create_table(
        "notices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("link", sa.Text(), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.Column("read_at", now, nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notices_user", "notices", ["user_id", sa.text("created_at desc")])
    op.create_table(
        "muted_notices",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "kind"),
    )


def downgrade() -> None:
    for table in (
        "muted_notices",
        "notices",
        "sso_draft",
        "session_limits",
        "access_review_items",
        "access_reviews",
    ):
        op.drop_table(table)
