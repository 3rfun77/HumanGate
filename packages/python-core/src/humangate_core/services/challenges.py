from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import CaptchaType, ChallengeStatus, IPRuleMode, SafeErrorCode
from humangate_core.models.entities import Challenge, VerificationToken
from humangate_core.rate_limits.types import RateLimitBackend
from humangate_core.rendering.generators import (
    MathChallengeGenerator,
    TextImageChallengeGenerator,
    normalize_answer,
)
from humangate_core.schemas.public import (
    ChallengeAnswerRequest,
    ChallengeAnswerResponse,
    ChallengeCreateRequest,
    ChallengeCreateResponse,
)
from humangate_core.security.hashing import constant_time_equals, hash_sensitive_value
from humangate_core.services.actions import ActionService
from humangate_core.services.domains import DomainService
from humangate_core.services.exceptions import NotFoundError, ServiceError, ValidationError
from humangate_core.services.ip_rules import IPRuleService
from humangate_core.services.projects import ProjectService
from humangate_core.services.rate_limits import RateLimitService
from humangate_core.services.tokens import TokenService
from humangate_core.services.validators import normalize_domain


class ChallengeService:
    """Challenge selection, procedural generation, and answer validation."""

    _supported_types = {CaptchaType.math, CaptchaType.text_image}

    def __init__(
        self,
        session: AsyncSession,
        token_service: TokenService,
        rate_limit_backend: RateLimitBackend | None = None,
    ) -> None:
        self.session = session
        self.token_service = token_service
        self.project_service = ProjectService(session)
        self.domain_service = DomainService(session)
        self.action_service = ActionService(session)
        self.ip_rule_service = IPRuleService(session)
        self.rate_limit_service = RateLimitService(session, backend=rate_limit_backend)

    async def create_challenge(
        self,
        data: ChallengeCreateRequest,
        *,
        remote_ip: str | None = None,
    ) -> ChallengeCreateResponse:
        project = await self.project_service.get_project_by_site_key(data.site_key)
        try:
            domain, _ = normalize_domain(data.domain)
        except ValueError as exc:
            raise ValidationError(
                "Domain is invalid.",
                error_code=SafeErrorCode.invalid_domain.value,
            ) from exc
        if not await self.domain_service.check_domain_allowlist(project.id, domain):
            raise ValidationError("Domain is not allowed for this project.", error_code=SafeErrorCode.invalid_domain.value)

        action = await self.action_service.get_action_config(project.id, data.action)
        if action.id is None:
            raise ValidationError("Unknown action cannot be persisted.", error_code=SafeErrorCode.unknown_action.value)

        bypass_rate_limit = False
        if remote_ip:
            ip_rule = await self.ip_rule_service.evaluate(
                project_id=project.id,
                action_id=action.id,
                remote_ip=remote_ip,
            )
            if ip_rule and ip_rule.mode == IPRuleMode.block:
                raise ValidationError("IP address is blocked.", error_code=SafeErrorCode.blocked_ip.value)
            if ip_rule and ip_rule.mode in {IPRuleMode.bypass_rate_limit, IPRuleMode.bypass_captcha}:
                bypass_rate_limit = True

        if not bypass_rate_limit:
            decision = await self.rate_limit_service.check_and_consume(
                project_id=project.id,
                action_id=action.id,
                identities={
                    "ip": remote_ip,
                    "session": data.session_id,
                    "domain": domain,
                    "site_key": project.site_key,
                    "action": action.name,
                    "user": None,
                    "email": None,
                },
            )
            if not decision.allowed:
                raise ValidationError(
                    "Rate limit exceeded.",
                    error_code=SafeErrorCode.rate_limited.value,
                    retry_after_seconds=decision.retry_after_seconds or 0,
                    rule_id=decision.rule_id or "",
                    rule_name=decision.rule_name or "",
                )

        challenge_type = self.select_challenge_type(action.captcha_type, action.fallback_captcha_type)
        rendered = self._generate(challenge_type, action.difficulty)
        challenge_id = uuid4()
        challenge_token = self.token_service.create_challenge_token(
            project_id=project.id,
            site_key=project.site_key,
            action=action.name,
            domain=domain,
            challenge_id=challenge_id,
            ttl_seconds=action.token_ttl_seconds,
            remote_ip=remote_ip,
            session_id=data.session_id,
        )
        answer_salt = uuid4().hex
        answer_hash = hash_sensitive_value(normalize_answer(rendered.private_answer), answer_salt)
        expires_at = datetime.fromtimestamp(
            self.token_service.verify_challenge_token(challenge_token).expires_at.timestamp(),
            tz=timezone.utc,
        )
        challenge = Challenge(
            id=challenge_id,
            project_id=project.id,
            action_id=action.id,
            domain=domain,
            challenge_type=challenge_type,
            difficulty=action.difficulty,
            challenge_token_hash=self.token_service.hash_token(challenge_token),
            answer_hash=answer_hash,
            metadata_json={
                "answer_salt": answer_salt,
                "renderer": rendered.metadata,
                "browser_metadata": data.browser_metadata,
            },
            status=ChallengeStatus.created,
            expires_at=expires_at,
        )
        self.session.add(challenge)
        await self.session.flush()
        return ChallengeCreateResponse(
            challenge_id=str(challenge.id),
            challenge_token=challenge_token,
            challenge_type=challenge.challenge_type.value,
            difficulty=challenge.difficulty.value,
            payload=rendered.public_payload,
            expires_in_seconds=action.token_ttl_seconds,
        )

    async def answer_challenge(
        self,
        challenge_id: UUID,
        data: ChallengeAnswerRequest,
        *,
        remote_ip: str | None = None,
    ) -> ChallengeAnswerResponse:
        try:
            token_payload = self.token_service.verify_challenge_token(data.challenge_token)
        except ServiceError as exc:
            return self._failed_answer(exc.details.get("error_code", SafeErrorCode.invalid_token.value))

        if token_payload.challenge_id != str(challenge_id):
            return self._failed_answer(SafeErrorCode.invalid_token.value)
        if data.domain:
            try:
                answer_domain, _ = normalize_domain(data.domain)
            except ValueError:
                return self._failed_answer(SafeErrorCode.invalid_domain.value)
            if answer_domain != token_payload.domain:
                return self._failed_answer(SafeErrorCode.invalid_domain.value)
        if token_payload.remote_ip_hash and self.token_service.hash_ip(remote_ip) != token_payload.remote_ip_hash:
            return self._failed_answer(SafeErrorCode.invalid_token.value)
        if token_payload.session_hash and self.token_service.hash_session(data.session_id) != token_payload.session_hash:
            return self._failed_answer(SafeErrorCode.invalid_token.value)

        challenge = await self.session.get(Challenge, challenge_id)
        if challenge is None:
            raise NotFoundError("Challenge was not found.", challenge_id=str(challenge_id))
        if challenge.challenge_token_hash != self.token_service.hash_token(data.challenge_token):
            return self._failed_answer(SafeErrorCode.invalid_token.value)
        if self._is_expired(challenge.expires_at):
            challenge.status = ChallengeStatus.expired
            await self.session.flush()
            return self._failed_answer(SafeErrorCode.expired_token.value)
        if challenge.status != ChallengeStatus.created:
            return self._failed_answer(SafeErrorCode.challenge_failed.value)

        if not self.validate_challenge_answer(challenge, data.answer):
            challenge.status = ChallengeStatus.failed
            await self.session.flush()
            return self._failed_answer(SafeErrorCode.challenge_failed.value)

        challenge.status = ChallengeStatus.solved
        challenge.solved_at = datetime.now(timezone.utc)
        response_token_ttl = 120
        response_token = self.token_service.create_response_token(
            project_id=challenge.project_id,
            site_key=token_payload.site_key,
            action=token_payload.action,
            domain=token_payload.domain,
            challenge_id=challenge.id,
            ttl_seconds=response_token_ttl,
            remote_ip=remote_ip,
            session_id=data.session_id,
        )
        verification_token = VerificationToken(
            project_id=challenge.project_id,
            action_id=challenge.action_id,
            token_hash=self.token_service.hash_token(response_token),
            challenge_id=challenge.id,
            domain=token_payload.domain,
            remote_ip_hash=self.token_service.hash_ip(remote_ip),
            session_hash=self.token_service.hash_session(data.session_id),
            expires_at=self.token_service.verify_response_token(response_token).expires_at,
        )
        self.session.add(verification_token)
        await self.session.flush()
        return ChallengeAnswerResponse(
            success=True,
            response_token=response_token,
            expires_in_seconds=response_token_ttl,
        )

    def validate_challenge_answer(self, challenge: Challenge, answer: str) -> bool:
        salt = str(challenge.metadata_json["answer_salt"])
        actual = hash_sensitive_value(normalize_answer(answer), salt)
        return constant_time_equals(actual, challenge.answer_hash)

    def select_challenge_type(
        self,
        preferred: CaptchaType,
        fallback: CaptchaType | None = None,
    ) -> CaptchaType:
        if preferred in self._supported_types:
            return preferred
        if fallback in self._supported_types:
            return fallback
        return CaptchaType.math

    def _generate(self, challenge_type: CaptchaType, difficulty):
        if challenge_type == CaptchaType.text_image:
            return TextImageChallengeGenerator().create(difficulty)
        return MathChallengeGenerator().create(difficulty)

    def _failed_answer(self, code: object) -> ChallengeAnswerResponse:
        return ChallengeAnswerResponse(success=False, error_codes=[str(code)])

    def _is_expired(self, expires_at: datetime) -> bool:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return expires_at <= datetime.now(timezone.utc)
