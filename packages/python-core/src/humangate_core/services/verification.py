from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import SafeErrorCode
from humangate_core.models.entities import Challenge, VerificationAttempt, VerificationToken
from humangate_core.rate_limits.types import RateLimitBackend
from humangate_core.schemas.public import VerifyRequest, VerifyResponse
from humangate_core.services.domains import DomainService
from humangate_core.services.exceptions import ServiceError
from humangate_core.services.keys import KeyService
from humangate_core.services.projects import ProjectService
from humangate_core.services.rate_limits import RateLimitService
from humangate_core.services.tokens import TokenService
from humangate_core.services.validators import normalize_domain


class VerificationService:
    """Server-side verification orchestration."""

    def __init__(
        self,
        session: AsyncSession,
        token_service: TokenService,
        key_service: KeyService | None = None,
        rate_limit_backend: RateLimitBackend | None = None,
    ) -> None:
        self.session = session
        self.token_service = token_service
        self.key_service = key_service or KeyService()
        self.project_service = ProjectService(session, key_service=self.key_service)
        self.domain_service = DomainService(session)
        self.rate_limit_service = RateLimitService(session, backend=rate_limit_backend)

    async def verify_token(self, data: VerifyRequest) -> VerifyResponse:
        try:
            payload = self.token_service.verify_response_token(data.response_token)
            project_id = UUID(payload.project_id)
        except (ServiceError, ValueError) as exc:
            return self._failure_from_exception(exc)

        project = None
        token_row = None
        challenge = None
        error_codes: list[str] = []
        rate_limited = False
        now = datetime.now(timezone.utc)
        try:
            project = await self.project_service.get_project(project_id)
            if not self.key_service.verify_secret_key(data.secret_key, project.secret_key_hash):
                error_codes.append(SafeErrorCode.invalid_secret.value)

            domain_valid = True
            try:
                expected_domain, _ = normalize_domain(data.domain)
            except ValueError:
                domain_valid = False
                expected_domain = data.domain
            if not domain_valid or expected_domain != payload.domain:
                error_codes.append(SafeErrorCode.invalid_domain.value)
            elif not await self.domain_service.check_domain_allowlist(project.id, expected_domain):
                error_codes.append(SafeErrorCode.invalid_domain.value)

            if data.expected_action != payload.action:
                error_codes.append(SafeErrorCode.invalid_action.value)

            token_row = await self.session.scalar(
                select(VerificationToken).where(
                    VerificationToken.token_hash == self.token_service.hash_token(data.response_token)
                )
            )
            if token_row is None:
                error_codes.append(SafeErrorCode.invalid_token.value)
            else:
                if token_row.used_at is not None:
                    error_codes.append(SafeErrorCode.duplicate_token.value)
                if self._is_expired(token_row.expires_at, now):
                    error_codes.append(SafeErrorCode.expired_token.value)
                if token_row.domain != payload.domain:
                    error_codes.append(SafeErrorCode.invalid_domain.value)
                if token_row.remote_ip_hash and token_row.remote_ip_hash != self.token_service.hash_ip(data.remote_ip):
                    error_codes.append(SafeErrorCode.invalid_token.value)
                if token_row.session_hash and token_row.session_hash != self.token_service.hash_session(data.session_id):
                    error_codes.append(SafeErrorCode.invalid_token.value)
                challenge = await self.session.get(Challenge, token_row.challenge_id)
                if challenge is None:
                    error_codes.append(SafeErrorCode.invalid_token.value)
                else:
                    decision = await self.rate_limit_service.check_and_consume(
                        project_id=project.id,
                        action_id=token_row.action_id,
                        identities={
                            "ip": data.remote_ip,
                            "session": data.session_id,
                            "domain": payload.domain,
                            "site_key": payload.site_key,
                            "action": payload.action,
                            "user": None,
                            "email": None,
                        },
                    )
                    if not decision.allowed:
                        rate_limited = True
                        error_codes.append(SafeErrorCode.rate_limited.value)

            success = not error_codes
            if success and token_row is not None:
                token_row.used_at = now

            await self._log_attempt(
                project_id=project.id,
                action_id=token_row.action_id if token_row else None,
                domain=payload.domain,
                remote_ip=data.remote_ip,
                user_agent=data.user_agent,
                success=success,
                error_codes=error_codes,
                challenge=challenge,
                replay_detected=SafeErrorCode.duplicate_token.value in error_codes,
                rate_limited=rate_limited,
            )
            await self.session.flush()
            return VerifyResponse(
                success=success,
                score=0.9 if success else 0.0,
                action=payload.action,
                domain=payload.domain,
                challenge_type=challenge.challenge_type.value if challenge else None,
                error_codes=error_codes,
                metadata={},
            )
        except ServiceError as exc:
            error_codes = [str(exc.details.get("error_code", SafeErrorCode.internal_error.value))]
            if project is not None:
                await self._log_attempt(
                    project_id=project.id,
                    action_id=token_row.action_id if token_row else None,
                    domain=payload.domain,
                    remote_ip=data.remote_ip,
                    user_agent=data.user_agent,
                    success=False,
                    error_codes=error_codes,
                    challenge=challenge,
                    replay_detected=False,
                    rate_limited=False,
                )
                await self.session.flush()
            return VerifyResponse(
                success=False,
                score=0.0,
                action=payload.action,
                domain=payload.domain,
                challenge_type=challenge.challenge_type.value if challenge else None,
                error_codes=error_codes,
                metadata={},
            )

    async def _log_attempt(
        self,
        *,
        project_id: UUID,
        action_id: UUID | None,
        domain: str | None,
        remote_ip: str | None,
        user_agent: str | None,
        success: bool,
        error_codes: list[str],
        challenge: Challenge | None,
        replay_detected: bool,
        rate_limited: bool,
    ) -> None:
        self.session.add(
            VerificationAttempt(
                project_id=project_id,
                action_id=action_id,
                domain=domain,
                remote_ip_hash=self.token_service.hash_ip(remote_ip),
                success=success,
                error_codes=error_codes,
                risk_score=0.9 if success else 0.0,
                challenge_type=challenge.challenge_type if challenge else None,
                rate_limited=rate_limited,
                bypassed=False,
                replay_detected=replay_detected,
                user_agent_hash=self.token_service.hash_session(user_agent),
            )
        )

    def _failure_from_exception(self, exc: Exception) -> VerifyResponse:
        if isinstance(exc, ServiceError):
            code = str(exc.details.get("error_code", SafeErrorCode.invalid_token.value))
        else:
            code = SafeErrorCode.invalid_token.value
        return VerifyResponse(success=False, score=0.0, error_codes=[code])

    def _is_expired(self, expires_at: datetime, now: datetime) -> bool:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return expires_at <= now
