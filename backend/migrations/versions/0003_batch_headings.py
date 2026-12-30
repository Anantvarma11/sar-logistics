"""keep the column order of each file"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("upload_batches", sa.Column("headings", sa.ARRAY(sa.Text()), nullable=True))
    # Older batches get their column names, though the original order is not known.
    op.execute(
        """
        UPDATE upload_batches SET headings = coalesce(
            (SELECT array_agg(name) FROM (
                SELECT jsonb_object_keys(cells) AS name FROM raw_records
                WHERE id = (
                    SELECT id FROM raw_records
                    WHERE batch_id = upload_batches.id ORDER BY row_number LIMIT 1
                )
            ) AS names),
            '{}'
        )
        """
    )
    op.alter_column("upload_batches", "headings", nullable=False)


def downgrade() -> None:
    op.drop_column("upload_batches", "headings")
