"""uploads raw records shipments and issues"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "upload_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=True),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("file_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("sheet_name", sa.Text(), nullable=True),
        sa.Column("column_mapping", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("mapping_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("date_basis", sa.Text(), nullable=False),
        sa.Column("available_fields", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("pipeline_version", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("rows_received", sa.Integer(), nullable=True),
        sa.Column("rows_accepted", sa.Integer(), nullable=True),
        sa.Column("rows_excluded", sa.Integer(), nullable=True),
        sa.Column("rows_held", sa.Integer(), nullable=True),
        sa.Column("rows_arrived_clean", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "date_basis in ('shipment_date', 'booking_date')", name="ck_batches_date_basis"
        ),
        sa.CheckConstraint(
            "status in ('processing', 'completed', 'failed')", name="ck_batches_status"
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_batches_completed_copy",
        "upload_batches",
        [
            sa.literal_column(
                "coalesce(owner_user_id, '00000000-0000-0000-0000-000000000000'::uuid)"
            ),
            "file_sha256",
            "mapping_hash",
            "pipeline_version",
        ],
        unique=True,
        postgresql_where=sa.text("status = 'completed'"),
    )
    op.create_table(
        "raw_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("cells", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(["batch_id"], ["upload_batches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_id", "row_number"),
    )
    op.create_table(
        "data_issues",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("raw_record_id", sa.Uuid(), nullable=True),
        sa.Column("rule_code", sa.Text(), nullable=False),
        sa.Column("field", sa.Text(), nullable=True),
        sa.Column("raw_value", sa.Text(), nullable=True),
        sa.Column("clean_value", sa.Text(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("needs_source_fix", sa.Boolean(), nullable=False),
        sa.Column(
            "details", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.CheckConstraint(
            "action in ('fixed', 'excluded', 'flagged', 'held')", name="ck_issues_action"
        ),
        sa.ForeignKeyConstraint(["batch_id"], ["upload_batches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["raw_record_id"], ["raw_records.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_issues_batch_rule", "data_issues", ["batch_id", "rule_code"], unique=False)
    op.create_index("ix_issues_raw_record", "data_issues", ["raw_record_id"], unique=False)
    op.create_table(
        "shipments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("raw_record_id", sa.Uuid(), nullable=False),
        sa.Column("row_status", sa.Text(), nullable=False),
        sa.Column("job_no", sa.Text(), nullable=True),
        sa.Column("job_date", sa.Date(), nullable=True),
        sa.Column("zone", sa.Text(), nullable=True),
        sa.Column("zone_code", sa.Text(), nullable=True),
        sa.Column("city", sa.Text(), nullable=True),
        sa.Column("branch", sa.Text(), nullable=True),
        sa.Column("salesperson", sa.Text(), nullable=True),
        sa.Column("customer", sa.Text(), nullable=True),
        sa.Column("trade_lane", sa.Text(), nullable=True),
        sa.Column("origin", sa.Text(), nullable=True),
        sa.Column("destination", sa.Text(), nullable=True),
        sa.Column("mode", sa.Text(), nullable=True),
        sa.Column("direction", sa.Text(), nullable=True),
        sa.Column("shipment_type", sa.Text(), nullable=True),
        sa.Column("containers", sa.Numeric(), nullable=True),
        sa.Column("currency", sa.Text(), nullable=True),
        sa.Column("revenue_paise", sa.BigInteger(), nullable=True),
        sa.Column("cost_paise", sa.BigInteger(), nullable=True),
        sa.Column("gp_paise", sa.BigInteger(), nullable=True),
        sa.Column("gp_supplied_paise", sa.BigInteger(), nullable=True),
        sa.Column("invoice_date", sa.Date(), nullable=True),
        sa.Column("payment_date", sa.Date(), nullable=True),
        sa.Column("status", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "row_status in ('accepted', 'excluded', 'held')", name="ck_shipments_row_status"
        ),
        sa.CheckConstraint(
            "gp_paise is null or gp_paise = revenue_paise - cost_paise", name="ck_shipments_gp"
        ),
        sa.ForeignKeyConstraint(["batch_id"], ["upload_batches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["raw_record_id"], ["raw_records.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("raw_record_id"),
    )
    op.create_index("ix_shipments_batch_date", "shipments", ["batch_id", "job_date"], unique=False)
    op.create_index("ix_shipments_batch_job", "shipments", ["batch_id", "job_no"], unique=False)
    op.create_index(
        "ix_shipments_batch_status", "shipments", ["batch_id", "row_status"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_shipments_batch_status", table_name="shipments")
    op.drop_index("ix_shipments_batch_job", table_name="shipments")
    op.drop_index("ix_shipments_batch_date", table_name="shipments")
    op.drop_table("shipments")
    op.drop_index("ix_issues_raw_record", table_name="data_issues")
    op.drop_index("ix_issues_batch_rule", table_name="data_issues")
    op.drop_table("data_issues")
    op.drop_table("raw_records")
    op.drop_index(
        "uq_batches_completed_copy",
        table_name="upload_batches",
        postgresql_where=sa.text("status = 'completed'"),
    )
    op.drop_table("upload_batches")
