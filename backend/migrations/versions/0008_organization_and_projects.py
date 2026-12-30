"""organization profile, business units, teams, projects and who can open them"""

from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

# The same ID as REVIEW_PROJECT_ID in app/org/projects.py, so renaming the project is safe.
REVIEW_PROJECT_ID = "5a8f6b1e-3c1d-4c52-9d5e-0f3b7a2c9e10"

now = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "organization_profile",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        *(
            sa.Column(name, sa.Text(), nullable=True)
            for name in (
                "legal_name", "industry", "address", "website", "contact_email", "contact_phone",
            )
        ),
        sa.Column("updated_at", now, nullable=False),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_organization_profile_one_row"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )  # fmt: skip
    op.create_table(
        "business_units",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("code", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_sample", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "teams",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("business_unit_id", sa.Uuid(), nullable=True),
        sa.Column("owner_user_id", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_sample", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.ForeignKeyConstraint(["business_unit_id"], ["business_units.id"]),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "team_members",
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("added_at", now, nullable=False),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("team_id", "user_id"),
    )
    projects = op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "project_access",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("team_id", sa.Uuid(), nullable=True),
        sa.Column("granted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("granted_at", now, nullable=False),
        sa.CheckConstraint(
            "(user_id is null) <> (team_id is null)", name="ck_project_access_user_or_team"
        ),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "team_id", name="uq_project_access_team"),
        sa.UniqueConstraint("project_id", "user_id", name="uq_project_access_user"),
    )
    op.add_column("users", sa.Column("business_unit_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "users_business_unit_id_fkey", "users", "business_units", ["business_unit_id"], ["id"]
    )
    op.add_column("upload_batches", sa.Column("project_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "upload_batches_project_id_fkey", "upload_batches", "projects", ["project_id"], ["id"]
    )
    op.create_foreign_key(
        "access_requests_project_id_fkey", "access_requests", "projects", ["project_id"], ["id"]
    )

    created = datetime.now(UTC)
    op.execute(
        sa.text(
            "INSERT INTO organization_profile (id, display_name, updated_at)"
            " VALUES (1, 'SAR Group', :now)"
        ).bindparams(now=created)
    )
    op.bulk_insert(
        projects,
        [
            {
                "id": REVIEW_PROJECT_ID,
                "name": "Sales and Operations Review",
                "description": "The shared SAR dataset",
                "is_active": True,
                "created_at": created,
            }
        ],
    )
    # Everyone who has an account keeps seeing what they saw before. Personal uploads stay private.
    attach = "UPDATE upload_batches SET project_id = :project WHERE owner_user_id IS NULL"
    op.execute(sa.text(attach).bindparams(sa.bindparam("project", REVIEW_PROJECT_ID, sa.Uuid())))
    op.execute(
        sa.text(
            "INSERT INTO project_access (id, project_id, user_id, granted_at)"
            " SELECT gen_random_uuid(), :project, id, now() FROM users"
        ).bindparams(sa.bindparam("project", REVIEW_PROJECT_ID, sa.Uuid()))
    )


def downgrade() -> None:
    op.drop_constraint("access_requests_project_id_fkey", "access_requests", type_="foreignkey")
    op.drop_column("upload_batches", "project_id")
    op.drop_column("users", "business_unit_id")
    for name in (
        "project_access",
        "projects",
        "team_members",
        "teams",
        "business_units",
        "organization_profile",
    ):
        op.drop_table(name)
