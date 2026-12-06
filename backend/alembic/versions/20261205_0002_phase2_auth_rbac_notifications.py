"""Phase 2: Enterprise auth, RBAC, approval workflow, sessions, and notifications.

Revision ID: 0002_phase2_auth_rbac
Revises: 0001_initial_foundation
Create Date: 2026-12-05

"""

from collections.abc import Sequence
from datetime import datetime, timezone
import uuid

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase2_auth_rbac"
down_revision: str | Sequence[str] | None = "0001_initial_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TARGET_EXAMS = [
    ("GROUP_1", "TNPSC Group I", "TNPSC குரூப் I", "Combined Civil Services Examination - I", 1),
    ("GROUP_2", "TNPSC Group II", "TNPSC குரூப் II", "Combined Civil Services Examination - II", 2),
    ("GROUP_2A", "TNPSC Group IIA", "TNPSC குரூப் IIA", "Combined Civil Services Examination - IIA", 3),
    ("GROUP_4", "TNPSC Group IV", "TNPSC குரூப் IV", "Group IV & VAO Ministerial Services", 4),
    ("OTHER_TNPSC", "Other TNPSC Examinations", "பிற TNPSC தேர்வுகள்", "Departmental & Technical TNPSC Exams", 5),
]

PERMISSIONS = [
    ("system:config", "Manage system-wide platform settings"),
    ("admin:manage_roles", "Manage administrator roles and permissions"),
    ("audit:read", "View platform audit logs"),
    ("reports:read", "Access executive reports and exports"),
    ("users:approve", "Approve or reject student registrations"),
    ("users:manage", "View and update user accounts"),
    ("users:suspend", "Suspend and reactivate user accounts"),
    ("exams:manage", "Manage examinations and schedules"),
    ("results:read", "View student test results and performance"),
    ("content:manage", "Manage study materials"),
    ("question_bank:manage", "Manage question bank items"),
    ("pyq:manage", "Manage previous year question papers"),
    ("ai_content:review", "Review AI-generated educational content"),
    ("student:learning", "Access approved learning modules"),
    ("student:mock_tests", "Attend mock tests"),
    ("student:ai_copilot", "Access AI Copilot"),
    ("profile:manage_own", "Manage personal profile and sessions"),
]

ROLE_MAP = {
    "SUPER_ADMIN": (
        "Complete platform administration, role governance, system config, and audit access",
        [p[0] for p in PERMISSIONS],
    ),
    "ADMIN": (
        "Student approval, user management, exam management, and educational content oversight",
        [
            "audit:read",
            "reports:read",
            "users:approve",
            "users:manage",
            "users:suspend",
            "exams:manage",
            "results:read",
            "content:manage",
            "question_bank:manage",
            "pyq:manage",
            "ai_content:review",
            "profile:manage_own",
        ],
    ),
    "CONTENT_MANAGER": (
        "Study materials, question banks, previous year papers, and AI content review",
        [
            "content:manage",
            "question_bank:manage",
            "pyq:manage",
            "ai_content:review",
            "profile:manage_own",
        ],
    ),
    "STUDENT": (
        "Approved aspirant learning access, mock tests, AI copilot, and personal profile",
        [
            "student:learning",
            "student:mock_tests",
            "student:ai_copilot",
            "profile:manage_own",
        ],
    ),
}


def upgrade() -> None:
    bind = op.get_bind()
    now = datetime.now(timezone.utc)

    # 1. Target examinations (DB-configurable)
    op.create_table(
        "target_examinations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=40), nullable=False, unique=True),
        sa.Column("name_en", sa.String(length=120), nullable=False),
        sa.Column("name_ta", sa.String(length=120), nullable=False),
        sa.Column("description_en", sa.Text(), nullable=True),
        sa.Column("description_ta", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_target_examinations_code", "target_examinations", ["code"], unique=True)

    exam_ids: dict[str, uuid.UUID] = {}
    exams_table = sa.table(
        "target_examinations",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("code", sa.String),
        sa.column("name_en", sa.String),
        sa.column("name_ta", sa.String),
        sa.column("description_en", sa.Text),
        sa.column("is_active", sa.Boolean),
        sa.column("display_order", sa.Integer),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    exam_rows = []
    for code, name_en, name_ta, desc_en, order in TARGET_EXAMS:
        eid = uuid.uuid4()
        exam_ids[code] = eid
        exam_rows.append(
            {
                "id": eid,
                "code": code,
                "name_en": name_en,
                "name_ta": name_ta,
                "description_en": desc_en,
                "is_active": True,
                "display_order": order,
                "created_at": now,
                "updated_at": now,
            }
        )
    op.bulk_insert(exams_table, exam_rows)

    # 2. Platform settings
    op.create_table(
        "platform_settings",
        sa.Column("key", sa.String(length=100), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "updated_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 3. RBAC tables
    op.create_table(
        "roles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=64), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    op.create_table(
        "permissions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("permission_key", sa.String(length=100), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_index("ix_permissions_permission_key", "permissions", ["permission_key"], unique=True)

    op.create_table(
        "role_permissions",
        sa.Column(
            "role_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "permission_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    op.create_table(
        "user_roles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "role_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "assigned_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),
    )
    op.create_index("ix_user_roles_user_id", "user_roles", ["user_id"])
    op.create_index("ix_user_roles_role_id", "user_roles", ["role_id"])

    # Seed permissions and roles
    perm_ids: dict[str, uuid.UUID] = {}
    perm_table = sa.table(
        "permissions",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("permission_key", sa.String),
        sa.column("description", sa.Text),
    )
    perm_rows = []
    for pkey, pdesc in PERMISSIONS:
        pid = uuid.uuid4()
        perm_ids[pkey] = pid
        perm_rows.append({"id": pid, "permission_key": pkey, "description": pdesc})
    op.bulk_insert(perm_table, perm_rows)

    role_ids: dict[str, uuid.UUID] = {}
    roles_table = sa.table(
        "roles",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    rp_table = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Uuid(as_uuid=True)),
        sa.column("permission_id", sa.Uuid(as_uuid=True)),
    )
    role_rows = []
    rp_rows = []
    for rname, (rdesc, pkeys) in ROLE_MAP.items():
        rid = uuid.uuid4()
        role_ids[rname] = rid
        role_rows.append({"id": rid, "name": rname, "description": rdesc, "created_at": now})
        for pk in pkeys:
            rp_rows.append({"role_id": rid, "permission_id": perm_ids[pk]})
    op.bulk_insert(roles_table, role_rows)
    op.bulk_insert(rp_table, rp_rows)

    # 4. Extend users table cleanly
    op.add_column("users", sa.Column("application_reference", sa.String(length=32), nullable=True))
    op.add_column("users", sa.Column("mobile_number", sa.String(length=20), nullable=True))
    op.add_column("users", sa.Column("profile_photo_url", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("district", sa.String(length=100), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "target_examination_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("target_examinations.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("users", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "notification_preferences",
            sa.JSON(),
            nullable=False,
            server_default='{"email": true, "in_app": true, "security_alerts": true}',
        ),
    )
    op.add_column(
        "users",
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("users", sa.Column("mfa_secret", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users", sa.Column("privacy_accepted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column(
            "account_status",
            sa.String(length=32),
            nullable=False,
            server_default="PENDING_APPROVAL",
        ),
    )

    if bind.dialect.name == "postgresql":
        op.execute(
            """
            UPDATE users
            SET account_status = CASE status::text
                WHEN 'active' THEN 'APPROVED'
                WHEN 'pending_approval' THEN 'PENDING_APPROVAL'
                WHEN 'rejected' THEN 'REJECTED'
                WHEN 'suspended' THEN 'SUSPENDED'
                ELSE 'PENDING_APPROVAL'
            END
            """
        )
        op.execute(
            "ALTER TABLE users ALTER COLUMN preferred_language DROP DEFAULT, "
            "ALTER COLUMN preferred_language TYPE VARCHAR(16) USING preferred_language::text, "
            "ALTER COLUMN preferred_language SET DEFAULT 'en'"
        )
        # Migrate any existing user_profiles & role assignments before dropping old columns
        op.execute(
            """
            UPDATE users u
            SET district = p.district,
                target_examination_id = te.id
            FROM user_profiles p
            LEFT JOIN target_examinations te ON te.code = p.target_exam::text
            WHERE p.user_id = u.id
            """
        )
        existing_users = bind.execute(sa.text("SELECT id, role::text FROM users")).fetchall()
        ur_rows = []
        for uid, old_role in existing_users:
            mapped_role = "ADMIN" if old_role == "admin" else "STUDENT"
            ur_rows.append(
                {
                    "id": uuid.uuid4(),
                    "user_id": uid,
                    "role_id": role_ids[mapped_role],
                    "assigned_by": None,
                    "assigned_at": now,
                }
            )
        if ur_rows:
            op.bulk_insert(
                sa.table(
                    "user_roles",
                    sa.column("id", sa.Uuid(as_uuid=True)),
                    sa.column("user_id", sa.Uuid(as_uuid=True)),
                    sa.column("role_id", sa.Uuid(as_uuid=True)),
                    sa.column("assigned_by", sa.Uuid(as_uuid=True)),
                    sa.column("assigned_at", sa.DateTime(timezone=True)),
                ),
                ur_rows,
            )

    op.drop_index("ix_users_status", table_name="users")
    op.drop_column("users", "status")
    op.drop_column("users", "role")
    op.drop_table("user_profiles")

    if bind.dialect.name == "postgresql":
        for enum_name in (
            "exam_track_enum",
            "preferred_language_enum",
            "account_status_enum",
            "user_role_enum",
        ):
            op.execute(f"DROP TYPE IF EXISTS {enum_name}")

    op.create_index(
        "ix_users_application_reference", "users", ["application_reference"], unique=True
    )
    op.create_index("ix_users_mobile_number", "users", ["mobile_number"], unique=True)
    op.create_index("ix_users_account_status", "users", ["account_status"])
    op.create_index("ix_users_target_examination_id", "users", ["target_examination_id"])

    # 5. Approval history, sessions, verification & reset tokens
    op.create_table(
        "user_approval_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column(
            "action_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_approval_history_user_id", "user_approval_history", ["user_id"])

    op.create_table(
        "refresh_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("device_information", sa.String(length=255), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("remember_me", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_refresh_sessions_user_id", "refresh_sessions", ["user_id"])
    op.create_index("ix_refresh_sessions_token_hash", "refresh_sessions", ["token_hash"], unique=True)

    op.create_table(
        "email_verification_tokens",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("target_email", sa.String(length=255), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_email_verification_tokens_user_id", "email_verification_tokens", ["user_id"]
    )
    op.create_index(
        "ix_email_verification_tokens_token_hash",
        "email_verification_tokens",
        ["token_hash"],
        unique=True,
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    op.create_index(
        "ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True
    )

    # 6. Extend notifications and add notification_deliveries
    op.add_column(
        "notifications",
        sa.Column(
            "notification_type", sa.String(length=64), nullable=False, server_default="system"
        ),
    )
    op.add_column("notifications", sa.Column("title", sa.String(length=255), nullable=True))
    op.add_column("notifications", sa.Column("message", sa.Text(), nullable=True))
    op.add_column("notifications", sa.Column("read_at", sa.DateTime(timezone=True), nullable=True))

    op.execute("UPDATE notifications SET title = COALESCE(title_en, 'Notification'), message = COALESCE(body_en, '')")
    op.alter_column("notifications", "title", nullable=False)
    op.alter_column("notifications", "message", nullable=False)
    op.alter_column("notifications", "title_en", type_=sa.String(length=255), nullable=True)
    op.alter_column("notifications", "title_ta", type_=sa.String(length=255), nullable=True)
    op.alter_column("notifications", "body_en", nullable=True)
    op.alter_column("notifications", "body_ta", nullable=True)
    op.drop_column("notifications", "category")
    op.drop_column("notifications", "updated_at")

    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "notification_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("notifications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column(
            "delivery_status", sa.String(length=32), nullable=False, server_default="pending"
        ),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_notification_deliveries_notification_id",
        "notification_deliveries",
        ["notification_id"],
    )

    # 7. Align audit_logs column names
    op.alter_column("audit_logs", "actor_id", new_column_name="actor_user_id")
    op.alter_column("audit_logs", "entity_type", new_column_name="resource_type")
    op.alter_column("audit_logs", "entity_id", new_column_name="resource_id")
    op.alter_column("audit_logs", "details", new_column_name="sanitized_metadata")
    op.drop_column("audit_logs", "updated_at")
    op.create_index("ix_audit_logs_actor_user_id", "audit_logs", ["actor_user_id"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_actor_user_id", table_name="audit_logs")
    op.add_column("audit_logs", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
    op.alter_column("audit_logs", "sanitized_metadata", new_column_name="details")
    op.alter_column("audit_logs", "resource_id", new_column_name="entity_id")
    op.alter_column("audit_logs", "resource_type", new_column_name="entity_type")
    op.alter_column("audit_logs", "actor_user_id", new_column_name="actor_id")

    op.drop_index("ix_notification_deliveries_notification_id", table_name="notification_deliveries")
    op.drop_table("notification_deliveries")
    op.add_column(
        "notifications", sa.Column("category", sa.String(length=50), nullable=False, server_default="system")
    )
    op.add_column("notifications", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
    op.drop_column("notifications", "read_at")
    op.drop_column("notifications", "message")
    op.drop_column("notifications", "title")
    op.drop_column("notifications", "notification_type")

    op.drop_index("ix_password_reset_tokens_token_hash", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")

    op.drop_index("ix_email_verification_tokens_token_hash", table_name="email_verification_tokens")
    op.drop_index("ix_email_verification_tokens_user_id", table_name="email_verification_tokens")
    op.drop_table("email_verification_tokens")

    op.drop_index("ix_refresh_sessions_token_hash", table_name="refresh_sessions")
    op.drop_index("ix_refresh_sessions_user_id", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")

    op.drop_index("ix_user_approval_history_user_id", table_name="user_approval_history")
    op.drop_table("user_approval_history")

    op.drop_index("ix_users_target_examination_id", table_name="users")
    op.drop_index("ix_users_account_status", table_name="users")
    op.drop_index("ix_users_mobile_number", table_name="users")
    op.drop_index("ix_users_application_reference", table_name="users")

    for col in (
        "account_status",
        "privacy_accepted_at",
        "terms_accepted_at",
        "mfa_secret",
        "mfa_enabled",
        "notification_preferences",
        "locked_until",
        "failed_login_attempts",
        "last_login_at",
        "email_verified_at",
        "target_examination_id",
        "district",
        "profile_photo_url",
        "mobile_number",
        "application_reference",
    ):
        op.drop_column("users", col)

    op.drop_index("ix_user_roles_role_id", table_name="user_roles")
    op.drop_index("ix_user_roles_user_id", table_name="user_roles")
    op.drop_table("user_roles")
    op.drop_table("role_permissions")
    op.drop_index("ix_permissions_permission_key", table_name="permissions")
    op.drop_table("permissions")
    op.drop_index("ix_roles_name", table_name="roles")
    op.drop_table("roles")
    op.drop_table("platform_settings")
    op.drop_index("ix_target_examinations_code", table_name="target_examinations")
    op.drop_table("target_examinations")
