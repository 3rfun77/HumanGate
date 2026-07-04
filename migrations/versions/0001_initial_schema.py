"""initial HumanGate schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-07-03 00:00:00
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

user_role = sa.Enum("owner", "admin", "developer", "viewer", native_enum=False, length=64)
project_status = sa.Enum("active", "disabled", "deleted", native_enum=False, length=64)
domain_status = sa.Enum("active", "disabled", native_enum=False, length=64)
unknown_action_policy = sa.Enum(
    "strict",
    "auto_create",
    "fallback_default",
    native_enum=False,
    length=64,
)
captcha_type = sa.Enum(
    "text_image",
    "math",
    "animated_text",
    "shaded_text",
    "slider_puzzle",
    "rotate_object",
    "drag_shape",
    "follow_path",
    "proof_of_work",
    "honeypot",
    "timing",
    "invisible",
    "audio",
    native_enum=False,
    length=64,
)
difficulty = sa.Enum("easy", "medium", "hard", "adaptive", native_enum=False, length=64)
challenge_status = sa.Enum("created", "solved", "failed", "expired", native_enum=False, length=64)
rate_limit_scope = sa.Enum(
    "ip",
    "session",
    "user",
    "email",
    "domain",
    "site_key",
    "action",
    "ip_action",
    "user_action",
    "domain_action",
    "site_key_action",
    native_enum=False,
    length=64,
)
rate_limit_algorithm = sa.Enum(
    "fixed_window",
    "sliding_window_log",
    "sliding_window_counter",
    "token_bucket",
    "leaky_bucket",
    "concurrency",
    "adaptive_risk",
    native_enum=False,
    length=64,
)
ip_rule_type = sa.Enum("whitelist", "blocklist", native_enum=False, length=64)
ip_rule_mode = sa.Enum(
    "bypass_captcha",
    "bypass_rate_limit",
    "lower_difficulty",
    "force_easy_captcha",
    "force_hard_captcha",
    "block",
    "allow_admin_access",
    native_enum=False,
    length=64,
)


def _ts_columns() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _created_at_column() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *_ts_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=False)

    op.create_table(
        "action_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("default_config_json", json_type, nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        *_ts_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_action_templates")),
        sa.UniqueConstraint("name", name=op.f("uq_action_templates_name")),
    )
    op.create_index(op.f("ix_action_templates_name"), "action_templates", ["name"], unique=False)

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("site_key", sa.String(length=96), nullable=False),
        sa.Column("secret_key_hash", sa.String(length=255), nullable=False),
        sa.Column("status", project_status, nullable=False),
        sa.Column("unknown_action_policy", unknown_action_policy, nullable=False),
        sa.Column("default_action_template", sa.String(length=64), nullable=False),
        *_ts_columns(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], name=op.f("fk_projects_owner_id_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projects")),
        sa.UniqueConstraint("owner_id", "slug", name="uq_projects_owner_slug"),
    )
    op.create_index("ix_projects_site_key", "projects", ["site_key"], unique=True)
    op.create_index(op.f("ix_projects_owner_id"), "projects", ["owner_id"], unique=False)

    op.create_table(
        "domains",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("domain", sa.String(length=253), nullable=False),
        sa.Column("is_wildcard", sa.Boolean(), nullable=False),
        sa.Column("status", domain_status, nullable=False),
        _created_at_column(),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_domains_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_domains")),
        sa.UniqueConstraint("project_id", "domain", name="uq_domains_project_domain"),
    )
    op.create_index(op.f("ix_domains_project_id"), "domains", ["project_id"], unique=False)
    op.create_index("ix_domains_project_status", "domains", ["project_id", "status"], unique=False)

    op.create_table(
        "themes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("config_json", json_type, nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        *_ts_columns(),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_themes_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_themes")),
        sa.UniqueConstraint("project_id", "name", name="uq_themes_project_name"),
    )
    op.create_index(op.f("ix_themes_project_id"), "themes", ["project_id"], unique=False)
    op.create_index("ix_themes_project_default", "themes", ["project_id", "is_default"], unique=False)

    op.create_table(
        "project_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("based_on_template_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("config_json", json_type, nullable=False),
        sa.Column("token_ttl_seconds", sa.Integer(), nullable=False),
        sa.Column("risk_threshold", sa.Float(), nullable=False),
        sa.Column("captcha_type", captcha_type, nullable=False),
        sa.Column("fallback_captcha_type", captcha_type, nullable=False),
        sa.Column("difficulty", difficulty, nullable=False),
        sa.Column("theme_id", postgresql.UUID(as_uuid=True), nullable=True),
        *_ts_columns(),
        sa.CheckConstraint("risk_threshold >= 0 AND risk_threshold <= 1", name=op.f("ck_project_actions_risk_threshold_range")),
        sa.CheckConstraint("token_ttl_seconds > 0", name=op.f("ck_project_actions_token_ttl_positive")),
        sa.ForeignKeyConstraint(["based_on_template_id"], ["action_templates.id"], name=op.f("fk_project_actions_based_on_template_id_action_templates"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_project_actions_project_id_projects"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["theme_id"], ["themes.id"], name=op.f("fk_project_actions_theme_id_themes"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_actions")),
        sa.UniqueConstraint("project_id", "name", name="uq_project_actions_project_name"),
    )
    op.create_index(op.f("ix_project_actions_based_on_template_id"), "project_actions", ["based_on_template_id"], unique=False)
    op.create_index(op.f("ix_project_actions_project_id"), "project_actions", ["project_id"], unique=False)
    op.create_index("ix_project_actions_project_enabled", "project_actions", ["project_id", "enabled"], unique=False)

    op.create_table(
        "rate_limit_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("scope", rate_limit_scope, nullable=False),
        sa.Column("algorithm", rate_limit_algorithm, nullable=False),
        sa.Column("limit", sa.Integer(), nullable=False),
        sa.Column("window_seconds", sa.Integer(), nullable=False),
        sa.Column("burst_size", sa.Integer(), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        *_ts_columns(),
        sa.CheckConstraint('"limit" > 0', name=op.f("ck_rate_limit_rules_limit_positive")),
        sa.CheckConstraint("burst_size IS NULL OR burst_size > 0", name=op.f("ck_rate_limit_rules_burst_size_positive")),
        sa.CheckConstraint("window_seconds > 0", name=op.f("ck_rate_limit_rules_window_seconds_positive")),
        sa.ForeignKeyConstraint(["action_id"], ["project_actions.id"], name=op.f("fk_rate_limit_rules_action_id_project_actions"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_rate_limit_rules_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rate_limit_rules")),
    )
    op.create_index(op.f("ix_rate_limit_rules_action_id"), "rate_limit_rules", ["action_id"], unique=False)
    op.create_index(op.f("ix_rate_limit_rules_project_id"), "rate_limit_rules", ["project_id"], unique=False)
    op.create_index("ix_rate_limit_rules_priority", "rate_limit_rules", ["project_id", "priority"], unique=False)
    op.create_index("ix_rate_limit_rules_project_action_enabled", "rate_limit_rules", ["project_id", "action_id", "enabled"], unique=False)

    op.create_table(
        "ip_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("cidr", sa.String(length=64), nullable=False),
        sa.Column("rule_type", ip_rule_type, nullable=False),
        sa.Column("mode", ip_rule_mode, nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        *_ts_columns(),
        sa.ForeignKeyConstraint(["action_id"], ["project_actions.id"], name=op.f("fk_ip_rules_action_id_project_actions"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_ip_rules_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ip_rules")),
    )
    op.create_index(op.f("ix_ip_rules_action_id"), "ip_rules", ["action_id"], unique=False)
    op.create_index(op.f("ix_ip_rules_project_id"), "ip_rules", ["project_id"], unique=False)
    op.create_index("ix_ip_rules_expires_at", "ip_rules", ["expires_at"], unique=False)
    op.create_index("ix_ip_rules_priority", "ip_rules", ["project_id", "priority"], unique=False)
    op.create_index("ix_ip_rules_project_action_enabled", "ip_rules", ["project_id", "action_id", "enabled"], unique=False)

    op.create_table(
        "challenges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("domain", sa.String(length=253), nullable=False),
        sa.Column("challenge_type", captcha_type, nullable=False),
        sa.Column("difficulty", difficulty, nullable=False),
        sa.Column("challenge_token_hash", sa.String(length=128), nullable=False),
        sa.Column("answer_hash", sa.String(length=255), nullable=False),
        sa.Column("metadata_json", json_type, nullable=False),
        sa.Column("status", challenge_status, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("solved_at", sa.DateTime(timezone=True), nullable=True),
        _created_at_column(),
        sa.ForeignKeyConstraint(["action_id"], ["project_actions.id"], name=op.f("fk_challenges_action_id_project_actions"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_challenges_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_challenges")),
    )
    op.create_index(op.f("ix_challenges_action_id"), "challenges", ["action_id"], unique=False)
    op.create_index(op.f("ix_challenges_project_id"), "challenges", ["project_id"], unique=False)
    op.create_index("ix_challenges_project_action_created", "challenges", ["project_id", "action_id", "created_at"], unique=False)
    op.create_index("ix_challenges_status_expires", "challenges", ["status", "expires_at"], unique=False)
    op.create_index("ix_challenges_token_hash", "challenges", ["challenge_token_hash"], unique=True)

    op.create_table(
        "verification_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("challenge_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("domain", sa.String(length=253), nullable=False),
        sa.Column("remote_ip_hash", sa.String(length=128), nullable=True),
        sa.Column("session_hash", sa.String(length=128), nullable=True),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        _created_at_column(),
        sa.ForeignKeyConstraint(["action_id"], ["project_actions.id"], name=op.f("fk_verification_tokens_action_id_project_actions"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["challenge_id"], ["challenges.id"], name=op.f("fk_verification_tokens_challenge_id_challenges"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_verification_tokens_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_verification_tokens")),
    )
    op.create_index(op.f("ix_verification_tokens_action_id"), "verification_tokens", ["action_id"], unique=False)
    op.create_index(op.f("ix_verification_tokens_challenge_id"), "verification_tokens", ["challenge_id"], unique=False)
    op.create_index(op.f("ix_verification_tokens_project_id"), "verification_tokens", ["project_id"], unique=False)
    op.create_index("ix_verification_tokens_expires_used", "verification_tokens", ["expires_at", "used_at"], unique=False)
    op.create_index("ix_verification_tokens_project_action_created", "verification_tokens", ["project_id", "action_id", "created_at"], unique=False)
    op.create_index("ix_verification_tokens_token_hash", "verification_tokens", ["token_hash"], unique=True)

    op.create_table(
        "verification_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("domain", sa.String(length=253), nullable=True),
        sa.Column("remote_ip_hash", sa.String(length=128), nullable=True),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("error_codes", json_type, nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=True),
        sa.Column("challenge_type", captcha_type, nullable=True),
        sa.Column("rate_limited", sa.Boolean(), nullable=False),
        sa.Column("bypassed", sa.Boolean(), nullable=False),
        sa.Column("replay_detected", sa.Boolean(), nullable=False),
        sa.Column("user_agent_hash", sa.String(length=128), nullable=True),
        _created_at_column(),
        sa.CheckConstraint("risk_score IS NULL OR (risk_score >= 0 AND risk_score <= 1)", name=op.f("ck_verification_attempts_risk_score_range")),
        sa.ForeignKeyConstraint(["action_id"], ["project_actions.id"], name=op.f("fk_verification_attempts_action_id_project_actions"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_verification_attempts_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_verification_attempts")),
    )
    op.create_index(op.f("ix_verification_attempts_action_id"), "verification_attempts", ["action_id"], unique=False)
    op.create_index(op.f("ix_verification_attempts_project_id"), "verification_attempts", ["project_id"], unique=False)
    op.create_index("ix_verification_attempts_project_action_created", "verification_attempts", ["project_id", "action_id", "created_at"], unique=False)
    op.create_index("ix_verification_attempts_project_success_created", "verification_attempts", ["project_id", "success", "created_at"], unique=False)
    op.create_index("ix_verification_attempts_remote_ip_created", "verification_attempts", ["remote_ip_hash", "created_at"], unique=False)
    op.create_index("ix_verification_attempts_replay_created", "verification_attempts", ["replay_detected", "created_at"], unique=False)

    op.create_table(
        "webhooks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("event_types", json_type, nullable=False),
        sa.Column("secret", sa.String(length=512), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        *_ts_columns(),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_webhooks_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_webhooks")),
    )
    op.create_index(op.f("ix_webhooks_project_id"), "webhooks", ["project_id"], unique=False)
    op.create_index("ix_webhooks_project_enabled", "webhooks", ["project_id", "enabled"], unique=False)

    op.create_table(
        "admin_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("target_type", sa.String(length=120), nullable=False),
        sa.Column("target_id", sa.String(length=120), nullable=True),
        sa.Column("metadata_json", json_type, nullable=False),
        _created_at_column(),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_admin_audit_logs_project_id_projects"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_admin_audit_logs_user_id_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_admin_audit_logs")),
    )
    op.create_index(op.f("ix_admin_audit_logs_project_id"), "admin_audit_logs", ["project_id"], unique=False)
    op.create_index(op.f("ix_admin_audit_logs_user_id"), "admin_audit_logs", ["user_id"], unique=False)
    op.create_index("ix_admin_audit_logs_project_created", "admin_audit_logs", ["project_id", "created_at"], unique=False)
    op.create_index("ix_admin_audit_logs_user_created", "admin_audit_logs", ["user_id", "created_at"], unique=False)

    _seed_action_templates()


def downgrade() -> None:
    op.drop_index("ix_admin_audit_logs_user_created", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_logs_project_created", table_name="admin_audit_logs")
    op.drop_index(op.f("ix_admin_audit_logs_user_id"), table_name="admin_audit_logs")
    op.drop_index(op.f("ix_admin_audit_logs_project_id"), table_name="admin_audit_logs")
    op.drop_table("admin_audit_logs")

    op.drop_index("ix_webhooks_project_enabled", table_name="webhooks")
    op.drop_index(op.f("ix_webhooks_project_id"), table_name="webhooks")
    op.drop_table("webhooks")

    op.drop_index("ix_verification_attempts_replay_created", table_name="verification_attempts")
    op.drop_index("ix_verification_attempts_remote_ip_created", table_name="verification_attempts")
    op.drop_index("ix_verification_attempts_project_success_created", table_name="verification_attempts")
    op.drop_index("ix_verification_attempts_project_action_created", table_name="verification_attempts")
    op.drop_index(op.f("ix_verification_attempts_project_id"), table_name="verification_attempts")
    op.drop_index(op.f("ix_verification_attempts_action_id"), table_name="verification_attempts")
    op.drop_table("verification_attempts")

    op.drop_index("ix_verification_tokens_token_hash", table_name="verification_tokens")
    op.drop_index("ix_verification_tokens_project_action_created", table_name="verification_tokens")
    op.drop_index("ix_verification_tokens_expires_used", table_name="verification_tokens")
    op.drop_index(op.f("ix_verification_tokens_project_id"), table_name="verification_tokens")
    op.drop_index(op.f("ix_verification_tokens_challenge_id"), table_name="verification_tokens")
    op.drop_index(op.f("ix_verification_tokens_action_id"), table_name="verification_tokens")
    op.drop_table("verification_tokens")

    op.drop_index("ix_challenges_token_hash", table_name="challenges")
    op.drop_index("ix_challenges_status_expires", table_name="challenges")
    op.drop_index("ix_challenges_project_action_created", table_name="challenges")
    op.drop_index(op.f("ix_challenges_project_id"), table_name="challenges")
    op.drop_index(op.f("ix_challenges_action_id"), table_name="challenges")
    op.drop_table("challenges")

    op.drop_index("ix_ip_rules_project_action_enabled", table_name="ip_rules")
    op.drop_index("ix_ip_rules_priority", table_name="ip_rules")
    op.drop_index("ix_ip_rules_expires_at", table_name="ip_rules")
    op.drop_index(op.f("ix_ip_rules_project_id"), table_name="ip_rules")
    op.drop_index(op.f("ix_ip_rules_action_id"), table_name="ip_rules")
    op.drop_table("ip_rules")

    op.drop_index("ix_rate_limit_rules_project_action_enabled", table_name="rate_limit_rules")
    op.drop_index("ix_rate_limit_rules_priority", table_name="rate_limit_rules")
    op.drop_index(op.f("ix_rate_limit_rules_project_id"), table_name="rate_limit_rules")
    op.drop_index(op.f("ix_rate_limit_rules_action_id"), table_name="rate_limit_rules")
    op.drop_table("rate_limit_rules")

    op.drop_index("ix_project_actions_project_enabled", table_name="project_actions")
    op.drop_index(op.f("ix_project_actions_project_id"), table_name="project_actions")
    op.drop_index(op.f("ix_project_actions_based_on_template_id"), table_name="project_actions")
    op.drop_table("project_actions")

    op.drop_index("ix_themes_project_default", table_name="themes")
    op.drop_index(op.f("ix_themes_project_id"), table_name="themes")
    op.drop_table("themes")

    op.drop_index("ix_domains_project_status", table_name="domains")
    op.drop_index(op.f("ix_domains_project_id"), table_name="domains")
    op.drop_table("domains")

    op.drop_index(op.f("ix_projects_owner_id"), table_name="projects")
    op.drop_index("ix_projects_site_key", table_name="projects")
    op.drop_table("projects")

    op.drop_index(op.f("ix_action_templates_name"), table_name="action_templates")
    op.drop_table("action_templates")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")


def _seed_action_templates() -> None:
    now = datetime.now(timezone.utc)
    table = sa.table(
        "action_templates",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("display_name", sa.String),
        sa.column("category", sa.String),
        sa.column("description", sa.Text),
        sa.column("default_config_json", json_type),
        sa.column("is_system", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    rows = []
    for row in DEFAULT_ACTION_TEMPLATES:
        rows.append({**row, "created_at": now, "updated_at": now})
    op.bulk_insert(table, rows)


DEFAULT_ACTION_TEMPLATES = [
    {
        "id": UUID("2f79d821-7191-4c1e-9930-d5411f2144f5"),
        "name": "login",
        "display_name": "Login",
        "category": "authentication",
        "description": "Protects normal user sign-in flows.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "math",
            "difficulty": "medium",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.55,
            "rate_limits": [
                {
                    "name": "login_ip_failed_10m",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 5,
                    "window_seconds": 600,
                },
                {
                    "name": "login_user_hour",
                    "scope": "user_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 10,
                    "window_seconds": 3600,
                },
                {
                    "name": "login_domain_hour",
                    "scope": "domain_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 100,
                    "window_seconds": 3600,
                },
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("1760f0bb-478b-42af-b05a-1a4267f1f111"),
        "name": "signup",
        "display_name": "Signup",
        "category": "registration",
        "description": "Protects account creation and trial signup flows.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "proof_of_work",
            "difficulty": "medium",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.6,
            "rate_limits": [
                {
                    "name": "signup_ip_minute",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 3,
                    "window_seconds": 60,
                },
                {
                    "name": "signup_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 20,
                    "window_seconds": 3600,
                },
                {
                    "name": "signup_domain_day",
                    "scope": "domain_action",
                    "algorithm": "fixed_window",
                    "limit": 1000,
                    "window_seconds": 86400,
                },
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("6a23b981-3f41-42b2-a1fa-07284d832df6"),
        "name": "password_reset",
        "display_name": "Password Reset",
        "category": "authentication",
        "description": "Protects password reset request forms.",
        "default_config_json": {
            "captcha_type": "math",
            "fallback_captcha_type": "text_image",
            "difficulty": "medium",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.55,
            "rate_limits": [
                {
                    "name": "password_reset_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 3,
                    "window_seconds": 3600,
                },
                {
                    "name": "password_reset_email_hour",
                    "scope": "email",
                    "algorithm": "sliding_window_counter",
                    "limit": 3,
                    "window_seconds": 3600,
                },
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("7d3fbcbf-4c57-4b8b-bf08-55e292952250"),
        "name": "contact_form",
        "display_name": "Contact Form",
        "category": "form",
        "description": "Protects public contact and lead forms.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "math",
            "difficulty": "easy",
            "token_ttl_seconds": 180,
            "risk_threshold": 0.45,
            "rate_limits": [
                {
                    "name": "contact_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 5,
                    "window_seconds": 3600,
                },
                {
                    "name": "contact_session_day",
                    "scope": "session",
                    "algorithm": "fixed_window",
                    "limit": 20,
                    "window_seconds": 86400,
                },
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("814c92cd-dd9e-4b65-a614-45d5ae83d85c"),
        "name": "comment_create",
        "display_name": "Comment Create",
        "category": "content",
        "description": "Protects public comment submission flows.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "math",
            "difficulty": "medium",
            "token_ttl_seconds": 180,
            "risk_threshold": 0.5,
            "rate_limits": [
                {
                    "name": "comment_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 10,
                    "window_seconds": 3600,
                }
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("6f881779-f4eb-4a12-9d98-0a3c0eb0d9cf"),
        "name": "newsletter_subscribe",
        "display_name": "Newsletter Subscribe",
        "category": "form",
        "description": "Protects lightweight subscription forms.",
        "default_config_json": {
            "captcha_type": "honeypot",
            "fallback_captcha_type": "math",
            "difficulty": "easy",
            "token_ttl_seconds": 180,
            "risk_threshold": 0.4,
            "rate_limits": [
                {
                    "name": "newsletter_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 10,
                    "window_seconds": 3600,
                }
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("3dd5299c-6960-452c-9c73-cf3ab57892ed"),
        "name": "checkout",
        "display_name": "Checkout",
        "category": "commerce",
        "description": "Protects checkout and purchase confirmation flows.",
        "default_config_json": {
            "captcha_type": "invisible",
            "fallback_captcha_type": "text_image",
            "difficulty": "adaptive",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.7,
            "rate_limits": [
                {
                    "name": "checkout_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "token_bucket",
                    "limit": 30,
                    "window_seconds": 3600,
                    "burst_size": 5,
                }
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("aa43393b-7da0-4228-ad94-c449f91fd7f0"),
        "name": "admin_login",
        "display_name": "Admin Login",
        "category": "authentication",
        "description": "Protects privileged admin authentication.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "proof_of_work",
            "difficulty": "hard",
            "token_ttl_seconds": 90,
            "risk_threshold": 0.75,
            "rate_limits": [
                {
                    "name": "admin_login_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 5,
                    "window_seconds": 3600,
                }
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("a88c353c-58bf-4ab8-8120-12ff843608f9"),
        "name": "api_request",
        "display_name": "API Request",
        "category": "api",
        "description": "Protects unauthenticated or abuse-prone API requests.",
        "default_config_json": {
            "captcha_type": "proof_of_work",
            "fallback_captcha_type": "invisible",
            "difficulty": "adaptive",
            "token_ttl_seconds": 60,
            "risk_threshold": 0.65,
            "rate_limits": [
                {
                    "name": "api_site_key_minute",
                    "scope": "site_key_action",
                    "algorithm": "token_bucket",
                    "limit": 120,
                    "window_seconds": 60,
                    "burst_size": 30,
                }
            ],
        },
        "is_system": True,
    },
    {
        "id": UUID("b5ce8a4b-f148-41d5-9fd7-f7a48d87ad8a"),
        "name": "default_form",
        "display_name": "Default Form",
        "category": "form",
        "description": "Safe default for custom form actions.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "math",
            "difficulty": "medium",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.5,
            "rate_limits": [
                {
                    "name": "default_form_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 10,
                    "window_seconds": 3600,
                }
            ],
        },
        "is_system": True,
    },
]
