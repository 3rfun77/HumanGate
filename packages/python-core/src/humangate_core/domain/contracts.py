from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from humangate_core.domain.enums import CaptchaType, Difficulty, SafeErrorCode


@dataclass(frozen=True)
class RequestContext:
    remote_ip: str | None
    user_agent: str | None
    session_id: str | None
    domain: str | None


@dataclass(frozen=True)
class ChallengeCreateInput:
    site_key: str
    action: str
    domain: str
    session_id: str | None = None
    browser_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChallengeCreateResult:
    challenge_id: str
    challenge_token: str
    challenge_type: CaptchaType
    difficulty: Difficulty
    payload: dict[str, Any]
    expires_in_seconds: int


@dataclass(frozen=True)
class VerifyInput:
    secret_key: str
    response_token: str
    expected_action: str
    domain: str
    remote_ip: str | None = None
    session_id: str | None = None
    user_agent: str | None = None


@dataclass(frozen=True)
class VerifyResult:
    success: bool
    score: float
    action: str | None = None
    domain: str | None = None
    challenge_type: CaptchaType | None = None
    error_codes: list[SafeErrorCode] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class ChallengeGenerator(Protocol):
    def create(self, difficulty: Difficulty) -> dict[str, Any]:
        """Return a procedural challenge payload and private answer material."""
