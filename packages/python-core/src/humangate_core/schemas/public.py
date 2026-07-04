from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ChallengeCreateRequest(BaseModel):
    site_key: str
    action: str
    domain: str
    session_id: str | None = None
    browser_metadata: dict[str, Any] = Field(default_factory=dict)


class ChallengeCreateResponse(BaseModel):
    challenge_id: str
    challenge_token: str
    challenge_type: str
    difficulty: str
    payload: dict[str, Any]
    expires_in_seconds: int


class ChallengeAnswerRequest(BaseModel):
    challenge_token: str
    answer: str
    domain: str | None = None
    session_id: str | None = None


class ChallengeAnswerResponse(BaseModel):
    success: bool
    response_token: str | None = None
    error_codes: list[str] = Field(default_factory=list)
    expires_in_seconds: int | None = None


class VerifyRequest(BaseModel):
    secret_key: str
    response_token: str
    expected_action: str
    domain: str
    remote_ip: str | None = None
    session_id: str | None = None
    user_agent: str | None = None


class VerifyResponse(BaseModel):
    success: bool
    score: float = 0.0
    action: str | None = None
    domain: str | None = None
    challenge_type: str | None = None
    error_codes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class TokenPayload(BaseModel):
    token_type: str
    token_id: str
    project_id: str
    site_key: str
    action: str
    domain: str
    challenge_id: str | None = None
    remote_ip_hash: str | None = None
    session_hash: str | None = None
    issued_at: datetime
    expires_at: datetime
    nonce: str


class ErrorResponse(BaseModel):
    error_codes: list[str]
    message: str = "CAPTCHA verification failed."
