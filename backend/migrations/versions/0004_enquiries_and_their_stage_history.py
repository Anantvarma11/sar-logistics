"""enquiries and their stage history"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "enquiries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("owner_name", sa.Text(), nullable=False),
        sa.Column("customer", sa.Text(), nullable=False),
        sa.Column("contact", sa.Text(), nullable=False),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("origin", sa.Text(), nullable=False),
        sa.Column("destination", sa.Text(), nullable=False),
        sa.Column("expected_volume", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("volume_unit", sa.Text(), nullable=False),
        sa.Column("follow_up_date", sa.Date(), nullable=False),
        sa.Column("stage", sa.Text(), server_default="New", nullable=False),
        sa.Column("is_sample", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("mode in ('Air', 'Sea')", name="ck_enquiries_mode"),
        sa.CheckConstraint("stage in ('New', 'Quoted', 'Won', 'Lost')", name="ck_enquiries_stage"),
        sa.CheckConstraint("expected_volume > 0", name="ck_enquiries_volume"),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_enquiries_user_stage_date",
        "enquiries",
        ["created_by_user_id", "stage", "follow_up_date"],
        unique=False,
    )
    op.create_table(
        "enquiry_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enquiry_id", sa.Uuid(), nullable=False),
        sa.Column("changed_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("from_stage", sa.Text(), nullable=True),
        sa.Column("to_stage", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(["enquiry_id"], ["enquiries.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_enquiry_events_enquiry", "enquiry_events", ["enquiry_id", "created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_enquiry_events_enquiry", table_name="enquiry_events")
    op.drop_table("enquiry_events")
    op.drop_index("ix_enquiries_user_stage_date", table_name="enquiries")
    op.drop_table("enquiries")
