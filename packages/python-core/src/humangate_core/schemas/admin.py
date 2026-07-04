from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ACTION_NAME_PATTERN = r"^[a-z][a-z0-9_.]{1,63}$"


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _normalize_domain(value: str) -> str:
    domain = value.strip().lower().rstrip(".")
    if not domain:
        raise ValueError("Domain is required.")
    if len(domain) > 253:
        raise ValueError("Domain must be 253 characters or fewer.")
    if "://" in domain or "/" in domain:
        raise ValueError("Domain must not include a scheme or path.")
    if domain.startswith("*."):
        suffix = domain[2:]
        if not suffix or "*" in suffix:
            raise ValueError("Wildcard domains must be in the form *.example.com.")
    elif "*" in domain:
        raise ValueError("Wildcard domains must be in the form *.example.com.")
    return domain


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    slug: str = Field(min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]{0,119}$")
    unknown_action_policy: str = "strict"
    default_action_template: str = "default_form"


class AdminLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class AdminUserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=1024)
    role: str = "developer"
    is_active: bool = True


class AdminUserUpdate(BaseModel):
    email: str | None = Field(default=None, min_length=3, max_length=320)
    password: str | None = Field(default=None, min_length=8, max_length=1024)
    role: str | None = None
    is_active: bool | None = None


class AdminUserRead(ORMModel):
    id: UUID
    email: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AdminLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    session_id: UUID
    user: AdminUserRead


class AdminSessionRead(ORMModel):
    id: UUID
    user_id: UUID
    remote_ip_hash: str | None = None
    user_agent_hash: str | None = None
    revoked_at: datetime | None = None
    last_used_at: datetime | None = None
    expires_at: datetime
    created_at: datetime


class AdminLogoutResponse(BaseModel):
    revoked: bool


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    status: str | None = None
    unknown_action_policy: str | None = None
    default_action_template: str | None = None


class ProjectRead(ORMModel):
    id: UUID
    name: str
    slug: str
    site_key: str
    status: str
    unknown_action_policy: str
    default_action_template: str
    created_at: datetime
    updated_at: datetime


class ProjectCreatedResponse(BaseModel):
    project: ProjectRead
    secret_key: str


class KeyRotationResponse(BaseModel):
    project: ProjectRead
    secret_key: str


class DomainCreate(BaseModel):
    domain: str
    is_wildcard: bool = False

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, value: str) -> str:
        return _normalize_domain(value)


class DomainRead(ORMModel):
    id: UUID
    project_id: UUID
    domain: str
    is_wildcard: bool
    status: str
    created_at: datetime


class ActionCreate(BaseModel):
    name: str = Field(pattern=ACTION_NAME_PATTERN)
    display_name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    based_on_template_id: str | None = None
    config_json: dict[str, Any] = Field(default_factory=dict)


class ActionUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    enabled: bool | None = None
    config_json: dict[str, Any] | None = None
    token_ttl_seconds: int | None = Field(default=None, gt=0, le=600)
    risk_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    captcha_type: str | None = None
    fallback_captcha_type: str | None = None
    difficulty: str | None = None
    theme_id: str | None = None


class ActionRead(ORMModel):
    id: UUID
    project_id: UUID
    name: str
    display_name: str
    enabled: bool
    captcha_type: str
    difficulty: str
    token_ttl_seconds: int
    risk_threshold: float


class ActionTemplateRead(ORMModel):
    id: UUID
    name: str
    display_name: str
    category: str
    description: str | None
    default_config_json: dict[str, Any]
    is_system: bool


class RateLimitRuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    scope: str
    algorithm: str
    limit: int = Field(gt=0)
    window_seconds: int = Field(gt=0)
    burst_size: int | None = Field(default=None, gt=0)
    priority: int = Field(default=100, ge=0)


class RateLimitRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    scope: str | None = None
    algorithm: str | None = None
    limit: int | None = Field(default=None, gt=0)
    window_seconds: int | None = Field(default=None, gt=0)
    burst_size: int | None = Field(default=None, gt=0)
    enabled: bool | None = None
    priority: int | None = Field(default=None, ge=0)


class RateLimitRuleRead(RateLimitRuleCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    action_id: UUID | None = None
    enabled: bool


class IPRuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    cidr: str = Field(min_length=3, max_length=64)
    rule_type: str
    mode: str
    priority: int = Field(default=100, ge=0)
    expires_at: datetime | None = None
    enabled: bool = True


class IPRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    cidr: str | None = Field(default=None, min_length=3, max_length=64)
    rule_type: str | None = None
    mode: str | None = None
    priority: int | None = Field(default=None, ge=0)
    expires_at: datetime | None = None
    enabled: bool | None = None


class IPRuleRead(IPRuleCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    action_id: UUID | None = None


class RiskScoreResult(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    reasons: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AnalyticsSummary(BaseModel):
    project_id: UUID
    period_start: datetime
    period_end: datetime
    challenges_created: int
    challenges_solved: int = 0
    challenges_failed: int = 0
    challenges_expired: int = 0
    verifications_success: int
    verifications_failed: int
    rate_limited: int
    blocked: int
    replay_detected: int
    success_rate: float = Field(ge=0.0, le=1.0)


class ActionAnalyticsRead(BaseModel):
    action_id: UUID
    action_name: str
    display_name: str
    challenges_created: int
    challenges_solved: int
    verifications_success: int
    verifications_failed: int
    rate_limited: int
    replay_detected: int
    blocked: int
    success_rate: float = Field(ge=0.0, le=1.0)


class VerificationLogRead(BaseModel):
    id: UUID
    project_id: UUID
    action_id: UUID | None = None
    domain: str | None = None
    remote_ip_hash: str | None = None
    success: bool
    error_codes: list[str] = Field(default_factory=list)
    risk_score: float | None = Field(default=None, ge=0.0, le=1.0)
    challenge_type: str | None = None
    rate_limited: bool
    bypassed: bool
    replay_detected: bool
    user_agent_hash: str | None = None
    created_at: datetime


class SecurityLogRead(VerificationLogRead):
    event_type: str
    severity: str
