from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Type
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SQLAlchemyEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from humangate_core.domain.enums import (
    CaptchaType,
    ChallengeStatus,
    Difficulty,
    DomainStatus,
    IPRuleMode,
    IPRuleType,
    ProjectStatus,
    RateLimitAlgorithm,
    RateLimitScope,
    UnknownActionPolicy,
    UserRole,
)
from humangate_core.models.base import Base, CreatedAtMixin, TimestampMixin

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _enum_type(enum_cls: Type[Enum]) -> SQLAlchemyEnum:
    return SQLAlchemyEnum(
        enum_cls,
        values_callable=lambda values: [item.value for item in values],
        native_enum=False,
        validate_strings=True,
        length=64,
    )


def uuid_pk() -> Mapped[UUID]:
    return mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(_enum_type(UserRole), default=UserRole.owner, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    projects: Mapped[List["Project"]] = relationship(back_populates="owner")
    audit_logs: Mapped[List["AdminAuditLog"]] = relationship(back_populates="user")
    admin_sessions: Mapped[List["AdminSession"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class AdminSession(Base, CreatedAtMixin):
    __tablename__ = "admin_sessions"
    __table_args__ = (
        Index("ix_admin_sessions_user_expires", "user_id", "expires_at"),
        Index("ix_admin_sessions_user_revoked", "user_id", "revoked_at"),
        Index("ix_admin_sessions_token_hash", "token_hash", unique=True),
    )

    id: Mapped[UUID] = uuid_pk()
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    remote_ip_hash: Mapped[Optional[str]] = mapped_column(String(128))
    user_agent_hash: Mapped[Optional[str]] = mapped_column(String(128))
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped["User"] = relationship(back_populates="admin_sessions")


class Project(Base, TimestampMixin):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("owner_id", "slug", name="uq_projects_owner_slug"),
        Index("ix_projects_site_key", "site_key", unique=True),
    )

    id: Mapped[UUID] = uuid_pk()
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    site_key: Mapped[str] = mapped_column(String(96), nullable=False)
    secret_key_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[ProjectStatus] = mapped_column(
        _enum_type(ProjectStatus),
        default=ProjectStatus.active,
        nullable=False,
    )
    unknown_action_policy: Mapped[UnknownActionPolicy] = mapped_column(
        _enum_type(UnknownActionPolicy),
        default=UnknownActionPolicy.strict,
        nullable=False,
    )
    default_action_template: Mapped[str] = mapped_column(
        String(64),
        default="default_form",
        nullable=False,
    )

    owner: Mapped["User"] = relationship(back_populates="projects")
    domains: Mapped[List["Domain"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    actions: Mapped[List["ProjectAction"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        foreign_keys="ProjectAction.project_id",
    )
    rate_limit_rules: Mapped[List["RateLimitRule"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    ip_rules: Mapped[List["IPRule"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    challenges: Mapped[List["Challenge"]] = relationship(back_populates="project")
    verification_tokens: Mapped[List["VerificationToken"]] = relationship(back_populates="project")
    verification_attempts: Mapped[List["VerificationAttempt"]] = relationship(back_populates="project")
    themes: Mapped[List["Theme"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        foreign_keys="Theme.project_id",
    )
    webhooks: Mapped[List["Webhook"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    audit_logs: Mapped[List["AdminAuditLog"]] = relationship(back_populates="project")


class Domain(Base, CreatedAtMixin):
    __tablename__ = "domains"
    __table_args__ = (
        UniqueConstraint("project_id", "domain", name="uq_domains_project_domain"),
        Index("ix_domains_project_status", "project_id", "status"),
    )

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    domain: Mapped[str] = mapped_column(String(253), nullable=False)
    is_wildcard: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[DomainStatus] = mapped_column(
        _enum_type(DomainStatus),
        default=DomainStatus.active,
        nullable=False,
    )

    project: Mapped["Project"] = relationship(back_populates="domains")


class ActionTemplate(Base, TimestampMixin):
    __tablename__ = "action_templates"

    id: Mapped[UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    default_config_json: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    project_actions: Mapped[List["ProjectAction"]] = relationship(back_populates="template")


class ProjectAction(Base, TimestampMixin):
    __tablename__ = "project_actions"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_project_actions_project_name"),
        CheckConstraint("token_ttl_seconds > 0", name="token_ttl_positive"),
        CheckConstraint("risk_threshold >= 0 AND risk_threshold <= 1", name="risk_threshold_range"),
        Index("ix_project_actions_project_enabled", "project_id", "enabled"),
    )

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    based_on_template_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("action_templates.id", ondelete="SET NULL"),
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_json: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    token_ttl_seconds: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    risk_threshold: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    captcha_type: Mapped[CaptchaType] = mapped_column(
        _enum_type(CaptchaType),
        default=CaptchaType.text_image,
        nullable=False,
    )
    fallback_captcha_type: Mapped[CaptchaType] = mapped_column(
        _enum_type(CaptchaType),
        default=CaptchaType.math,
        nullable=False,
    )
    difficulty: Mapped[Difficulty] = mapped_column(
        _enum_type(Difficulty),
        default=Difficulty.medium,
        nullable=False,
    )
    theme_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("themes.id", ondelete="SET NULL"))

    project: Mapped["Project"] = relationship(
        back_populates="actions",
        foreign_keys=[project_id],
    )
    template: Mapped[Optional["ActionTemplate"]] = relationship(back_populates="project_actions")
    theme: Mapped[Optional["Theme"]] = relationship(
        back_populates="actions",
        foreign_keys=[theme_id],
    )
    rate_limit_rules: Mapped[List["RateLimitRule"]] = relationship(
        back_populates="action",
        cascade="all, delete-orphan",
    )
    ip_rules: Mapped[List["IPRule"]] = relationship(
        back_populates="action",
        cascade="all, delete-orphan",
    )
    challenges: Mapped[List["Challenge"]] = relationship(back_populates="action")
    verification_tokens: Mapped[List["VerificationToken"]] = relationship(back_populates="action")
    verification_attempts: Mapped[List["VerificationAttempt"]] = relationship(back_populates="action")


class RateLimitRule(Base, TimestampMixin):
    __tablename__ = "rate_limit_rules"
    __table_args__ = (
        CheckConstraint('"limit" > 0', name="limit_positive"),
        CheckConstraint("window_seconds > 0", name="window_seconds_positive"),
        CheckConstraint("burst_size IS NULL OR burst_size > 0", name="burst_size_positive"),
        Index("ix_rate_limit_rules_project_action_enabled", "project_id", "action_id", "enabled"),
        Index("ix_rate_limit_rules_priority", "project_id", "priority"),
    )

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("project_actions.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    scope: Mapped[RateLimitScope] = mapped_column(_enum_type(RateLimitScope), nullable=False)
    algorithm: Mapped[RateLimitAlgorithm] = mapped_column(
        _enum_type(RateLimitAlgorithm),
        default=RateLimitAlgorithm.sliding_window_counter,
        nullable=False,
    )
    limit: Mapped[int] = mapped_column("limit", Integer, nullable=False)
    window_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    burst_size: Mapped[Optional[int]] = mapped_column(Integer)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="rate_limit_rules")
    action: Mapped[Optional["ProjectAction"]] = relationship(back_populates="rate_limit_rules")


class IPRule(Base, TimestampMixin):
    __tablename__ = "ip_rules"
    __table_args__ = (
        Index("ix_ip_rules_project_action_enabled", "project_id", "action_id", "enabled"),
        Index("ix_ip_rules_priority", "project_id", "priority"),
        Index("ix_ip_rules_expires_at", "expires_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("project_actions.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    cidr: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_type: Mapped[IPRuleType] = mapped_column(_enum_type(IPRuleType), nullable=False)
    mode: Mapped[IPRuleMode] = mapped_column(_enum_type(IPRuleMode), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="ip_rules")
    action: Mapped[Optional["ProjectAction"]] = relationship(back_populates="ip_rules")


class Challenge(Base, CreatedAtMixin):
    __tablename__ = "challenges"
    __table_args__ = (
        Index("ix_challenges_project_action_created", "project_id", "action_id", "created_at"),
        Index("ix_challenges_token_hash", "challenge_token_hash", unique=True),
        Index("ix_challenges_status_expires", "status", "expires_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action_id: Mapped[UUID] = mapped_column(
        ForeignKey("project_actions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    domain: Mapped[str] = mapped_column(String(253), nullable=False)
    challenge_type: Mapped[CaptchaType] = mapped_column(_enum_type(CaptchaType), nullable=False)
    difficulty: Mapped[Difficulty] = mapped_column(_enum_type(Difficulty), nullable=False)
    challenge_token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    answer_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    status: Mapped[ChallengeStatus] = mapped_column(
        _enum_type(ChallengeStatus),
        default=ChallengeStatus.created,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    solved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    project: Mapped["Project"] = relationship(back_populates="challenges")
    action: Mapped["ProjectAction"] = relationship(back_populates="challenges")
    verification_tokens: Mapped[List["VerificationToken"]] = relationship(back_populates="challenge")


class VerificationToken(Base, CreatedAtMixin):
    __tablename__ = "verification_tokens"
    __table_args__ = (
        Index("ix_verification_tokens_token_hash", "token_hash", unique=True),
        Index("ix_verification_tokens_project_action_created", "project_id", "action_id", "created_at"),
        Index("ix_verification_tokens_expires_used", "expires_at", "used_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action_id: Mapped[UUID] = mapped_column(
        ForeignKey("project_actions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    challenge_id: Mapped[UUID] = mapped_column(
        ForeignKey("challenges.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    domain: Mapped[str] = mapped_column(String(253), nullable=False)
    remote_ip_hash: Mapped[Optional[str]] = mapped_column(String(128))
    session_hash: Mapped[Optional[str]] = mapped_column(String(128))
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    project: Mapped["Project"] = relationship(back_populates="verification_tokens")
    action: Mapped["ProjectAction"] = relationship(back_populates="verification_tokens")
    challenge: Mapped["Challenge"] = relationship(back_populates="verification_tokens")


class VerificationAttempt(Base, CreatedAtMixin):
    __tablename__ = "verification_attempts"
    __table_args__ = (
        CheckConstraint("risk_score IS NULL OR (risk_score >= 0 AND risk_score <= 1)", name="risk_score_range"),
        Index("ix_verification_attempts_project_action_created", "project_id", "action_id", "created_at"),
        Index("ix_verification_attempts_project_success_created", "project_id", "success", "created_at"),
        Index("ix_verification_attempts_remote_ip_created", "remote_ip_hash", "created_at"),
        Index("ix_verification_attempts_replay_created", "replay_detected", "created_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("project_actions.id", ondelete="SET NULL"),
        index=True,
    )
    domain: Mapped[Optional[str]] = mapped_column(String(253))
    remote_ip_hash: Mapped[Optional[str]] = mapped_column(String(128))
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    error_codes: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    risk_score: Mapped[Optional[float]] = mapped_column(Float)
    challenge_type: Mapped[Optional[CaptchaType]] = mapped_column(_enum_type(CaptchaType))
    rate_limited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bypassed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    replay_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    user_agent_hash: Mapped[Optional[str]] = mapped_column(String(128))

    project: Mapped["Project"] = relationship(back_populates="verification_attempts")
    action: Mapped[Optional["ProjectAction"]] = relationship(back_populates="verification_attempts")


class Theme(Base, TimestampMixin):
    __tablename__ = "themes"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_themes_project_name"),
        Index("ix_themes_project_default", "project_id", "is_default"),
    )

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    config_json: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    project: Mapped["Project"] = relationship(
        back_populates="themes",
        foreign_keys=[project_id],
    )
    actions: Mapped[List["ProjectAction"]] = relationship(
        back_populates="theme",
        foreign_keys="ProjectAction.theme_id",
    )


class Webhook(Base, TimestampMixin):
    __tablename__ = "webhooks"
    __table_args__ = (Index("ix_webhooks_project_enabled", "project_id", "enabled"),)

    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    event_types: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    secret: Mapped[str] = mapped_column(String(512), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="webhooks")


class AdminAuditLog(Base, CreatedAtMixin):
    __tablename__ = "admin_audit_logs"
    __table_args__ = (
        Index("ix_admin_audit_logs_project_created", "project_id", "created_at"),
        Index("ix_admin_audit_logs_user_created", "user_id", "created_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"),
        index=True,
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    target_type: Mapped[str] = mapped_column(String(120), nullable=False)
    target_id: Mapped[Optional[str]] = mapped_column(String(120))
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    user: Mapped["User"] = relationship(back_populates="audit_logs")
    project: Mapped[Optional["Project"]] = relationship(back_populates="audit_logs")
