"""roles, permissions and audit history"""

import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

VIEW_ALL = ["data.view", "data.upload", "dashboard.view", "crm.view", "crm.edit", "org.view"]
# The list as it was at this version. tests/test_access_rules.py compares it with the code.
ROLES = [
    (
        "administrator",
        "Administrator",
        "Can do everything",
        [
            *VIEW_ALL, "org.manage", "access.view", "users.manage", "roles.manage",
            "projects.manage", "requests.decide", "reviews.manage", "security.manage",
            "support.manage",
        ],
    ),
    (
        "manager",
        "Manager",
        "Works with data and enquiries, and decides access requests",
        [*VIEW_ALL, "access.view", "requests.decide"],
    ),
    (
        "analyst",
        "Analyst",
        "Works with data and the Dashboard",
        ["data.view", "data.upload", "dashboard.view", "org.view"],
    ),
    (
        "salesperson",
        "Salesperson",
        "Works with their own enquiries and sees the Dashboard",
        ["dashboard.view", "crm.view", "crm.edit", "org.view"],
    ),
    (
        "reviewer",
        "Reviewer",
        "Uses every main page, and can look at organization and access settings",
        [*VIEW_ALL, "access.view"],
    ),
]  # fmt: skip


def upgrade() -> None:
    for name in ("is_shared", "is_sample", "must_change_password"):
        column = sa.Column(name, sa.Boolean(), server_default=sa.text("false"), nullable=False)
        op.add_column("users", column)
    op.add_column("users", sa.Column("job_title", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("contact_email", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("last_sign_in_at", sa.DateTime(timezone=True), nullable=True))

    roles = op.create_table(
        "roles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
        sa.UniqueConstraint("name"),
    )
    role_permissions = op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("permission_key", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "permission_key"),
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("granted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id", "role_id"),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("actor_label", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("target_type", sa.Text(), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=True),
        sa.Column("target_label", sa.Text(), nullable=False),
        sa.Column("details", postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column("request_id", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_time", "audit_events", [sa.text("occurred_at desc")])
    op.create_index(
        "ix_audit_events_actor", "audit_events", ["actor_user_id", sa.text("occurred_at desc")]
    )
    op.create_index("ix_audit_events_target", "audit_events", ["target_type", "target_id"])
    op.execute(
        """
        CREATE FUNCTION refuse_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'The audit history cannot be changed';
        END $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_events_are_permanent BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW EXECUTE FUNCTION refuse_audit_change()
        """
    )

    now = datetime.now(UTC)
    ids = {key: uuid.uuid4() for key, *_ in ROLES}
    op.bulk_insert(
        roles,
        [
            {
                "id": ids[key],
                "key": key,
                "name": name,
                "description": description,
                "is_system": True,
                "created_at": now,
            }
            for key, name, description, _ in ROLES
        ],
    )
    op.bulk_insert(
        role_permissions,
        [
            {"role_id": ids[key], "permission_key": permission}
            for key, _, _, permissions in ROLES
            for permission in permissions
        ],
    )
    # Everyone keeps what they could do before. Nobody becomes an administrator by themselves.
    op.execute(
        """
        INSERT INTO user_roles (user_id, role_id, granted_at)
        SELECT users.id, roles.id, now() FROM users CROSS JOIN roles WHERE roles.key = 'reviewer'
        """
    )


def downgrade() -> None:
    op.drop_table("audit_events")
    op.execute("DROP FUNCTION refuse_audit_change()")
    op.drop_table("user_roles")
    op.drop_table("role_permissions")
    op.drop_table("roles")
    for name in (
        "last_sign_in_at",
        "contact_email",
        "job_title",
        "must_change_password",
        "is_sample",
        "is_shared",
    ):
        op.drop_column("users", name)
