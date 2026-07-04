from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import ChallengeStatus, SafeErrorCode
from humangate_core.models.entities import Challenge, ProjectAction, VerificationAttempt
from humangate_core.schemas.admin import (
    ActionAnalyticsRead,
    AnalyticsSummary,
    SecurityLogRead,
    VerificationLogRead,
)
from humangate_core.services.exceptions import ValidationError


class AnalyticsService:
    """Read-side analytics over the PostgreSQL event tables."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_overview(
        self,
        *,
        project_id: UUID,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> AnalyticsSummary:
        period_start, period_end = self._resolve_window(period_start, period_end)

        challenge_rows = await self.session.execute(
            select(Challenge.status, func.count(Challenge.id))
            .where(
                Challenge.project_id == project_id,
                Challenge.created_at >= period_start,
                Challenge.created_at < period_end,
            )
            .group_by(Challenge.status)
        )
        challenge_counts = {status: count for status, count in challenge_rows.all()}
        attempts = await self._attempts_for_window(project_id=project_id, period_start=period_start, period_end=period_end)

        verifications_success = sum(1 for attempt in attempts if attempt.success)
        verifications_failed = len(attempts) - verifications_success
        blocked = sum(1 for attempt in attempts if self._has_error(attempt, SafeErrorCode.blocked_ip.value))
        replay_detected = sum(1 for attempt in attempts if attempt.replay_detected)
        rate_limited = sum(1 for attempt in attempts if attempt.rate_limited)
        total_verifications = verifications_success + verifications_failed

        return AnalyticsSummary(
            project_id=project_id,
            period_start=period_start,
            period_end=period_end,
            challenges_created=sum(challenge_counts.values()),
            challenges_solved=challenge_counts.get(ChallengeStatus.solved, 0),
            challenges_failed=challenge_counts.get(ChallengeStatus.failed, 0),
            challenges_expired=challenge_counts.get(ChallengeStatus.expired, 0),
            verifications_success=verifications_success,
            verifications_failed=verifications_failed,
            rate_limited=rate_limited,
            blocked=blocked,
            replay_detected=replay_detected,
            success_rate=verifications_success / total_verifications if total_verifications else 0.0,
        )

    async def get_action_summaries(
        self,
        *,
        project_id: UUID,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> list[ActionAnalyticsRead]:
        period_start, period_end = self._resolve_window(period_start, period_end)

        action_rows = await self.session.scalars(
            select(ProjectAction)
            .where(ProjectAction.project_id == project_id)
            .order_by(ProjectAction.name.asc())
        )
        summaries = {
            action.id: ActionAnalyticsRead(
                action_id=action.id,
                action_name=action.name,
                display_name=action.display_name,
                challenges_created=0,
                challenges_solved=0,
                verifications_success=0,
                verifications_failed=0,
                rate_limited=0,
                replay_detected=0,
                blocked=0,
                success_rate=0.0,
            )
            for action in action_rows.all()
        }

        challenge_rows = await self.session.execute(
            select(
                Challenge.action_id,
                func.count(Challenge.id),
                func.sum(case((Challenge.status == ChallengeStatus.solved, 1), else_=0)),
            )
            .where(
                Challenge.project_id == project_id,
                Challenge.created_at >= period_start,
                Challenge.created_at < period_end,
            )
            .group_by(Challenge.action_id)
        )
        for action_id, created, solved in challenge_rows.all():
            summary = summaries.get(action_id)
            if summary is None:
                continue
            summary.challenges_created = created or 0
            summary.challenges_solved = solved or 0

        attempts = await self._attempts_for_window(project_id=project_id, period_start=period_start, period_end=period_end)
        for attempt in attempts:
            if attempt.action_id is None:
                continue
            summary = summaries.get(attempt.action_id)
            if summary is None:
                continue
            if attempt.success:
                summary.verifications_success += 1
            else:
                summary.verifications_failed += 1
            if attempt.rate_limited:
                summary.rate_limited += 1
            if attempt.replay_detected:
                summary.replay_detected += 1
            if self._has_error(attempt, SafeErrorCode.blocked_ip.value):
                summary.blocked += 1

        for summary in summaries.values():
            total = summary.verifications_success + summary.verifications_failed
            summary.success_rate = summary.verifications_success / total if total else 0.0
        return list(summaries.values())

    async def list_verification_logs(
        self,
        *,
        project_id: UUID,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        action_id: UUID | None = None,
        success: bool | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[VerificationLogRead]:
        period_start, period_end = self._resolve_window(period_start, period_end)
        stmt = (
            select(VerificationAttempt)
            .where(
                VerificationAttempt.project_id == project_id,
                VerificationAttempt.created_at >= period_start,
                VerificationAttempt.created_at < period_end,
            )
            .order_by(VerificationAttempt.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if action_id is not None:
            stmt = stmt.where(VerificationAttempt.action_id == action_id)
        if success is not None:
            stmt = stmt.where(VerificationAttempt.success == success)

        attempts = await self.session.scalars(stmt)
        return [self._verification_log_from_attempt(attempt) for attempt in attempts.all()]

    async def list_security_logs(
        self,
        *,
        project_id: UUID,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        action_id: UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[SecurityLogRead]:
        period_start, period_end = self._resolve_window(period_start, period_end)
        stmt = (
            select(VerificationAttempt)
            .where(
                VerificationAttempt.project_id == project_id,
                VerificationAttempt.created_at >= period_start,
                VerificationAttempt.created_at < period_end,
                (
                    (VerificationAttempt.success.is_(False))
                    | (VerificationAttempt.rate_limited.is_(True))
                    | (VerificationAttempt.replay_detected.is_(True))
                    | (VerificationAttempt.bypassed.is_(True))
                ),
            )
            .order_by(VerificationAttempt.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if action_id is not None:
            stmt = stmt.where(VerificationAttempt.action_id == action_id)

        attempts = await self.session.scalars(stmt)
        return [self._security_log_from_attempt(attempt) for attempt in attempts.all()]

    @staticmethod
    def classify_security_attempt(attempt: VerificationAttempt) -> tuple[str, str]:
        error_codes = set(attempt.error_codes or [])
        if attempt.replay_detected or SafeErrorCode.duplicate_token.value in error_codes:
            return "token_replay", "high"
        if SafeErrorCode.blocked_ip.value in error_codes:
            return "blocked_ip", "high"
        if SafeErrorCode.invalid_secret.value in error_codes:
            return "invalid_secret", "high"
        if attempt.rate_limited or SafeErrorCode.rate_limited.value in error_codes:
            return "rate_limited", "medium"
        if SafeErrorCode.low_score.value in error_codes:
            return "low_score", "medium"
        if SafeErrorCode.invalid_token.value in error_codes:
            return "invalid_token", "medium"
        if attempt.bypassed:
            return "bypassed", "low"
        return "verification_failure", "low"

    async def _attempts_for_window(
        self,
        *,
        project_id: UUID,
        period_start: datetime,
        period_end: datetime,
    ) -> list[VerificationAttempt]:
        attempts = await self.session.scalars(
            select(VerificationAttempt).where(
                VerificationAttempt.project_id == project_id,
                VerificationAttempt.created_at >= period_start,
                VerificationAttempt.created_at < period_end,
            )
        )
        return list(attempts.all())

    def _verification_log_from_attempt(self, attempt: VerificationAttempt) -> VerificationLogRead:
        return VerificationLogRead(
            id=attempt.id,
            project_id=attempt.project_id,
            action_id=attempt.action_id,
            domain=attempt.domain,
            remote_ip_hash=attempt.remote_ip_hash,
            success=attempt.success,
            error_codes=attempt.error_codes or [],
            risk_score=attempt.risk_score,
            challenge_type=attempt.challenge_type.value if attempt.challenge_type else None,
            rate_limited=attempt.rate_limited,
            bypassed=attempt.bypassed,
            replay_detected=attempt.replay_detected,
            user_agent_hash=attempt.user_agent_hash,
            created_at=attempt.created_at,
        )

    def _security_log_from_attempt(self, attempt: VerificationAttempt) -> SecurityLogRead:
        base = self._verification_log_from_attempt(attempt).model_dump()
        event_type, severity = self.classify_security_attempt(attempt)
        return SecurityLogRead(**base, event_type=event_type, severity=severity)

    def _resolve_window(
        self,
        period_start: datetime | None,
        period_end: datetime | None,
    ) -> tuple[datetime, datetime]:
        end = self._normalize_datetime(period_end) if period_end else datetime.now(timezone.utc)
        start = self._normalize_datetime(period_start) if period_start else end - timedelta(days=7)
        if start >= end:
            raise ValidationError("Analytics period_start must be before period_end.")
        return start, end

    def _normalize_datetime(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _has_error(self, attempt: VerificationAttempt, code: str) -> bool:
        return code in set(attempt.error_codes or [])
