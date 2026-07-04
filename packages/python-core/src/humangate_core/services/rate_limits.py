from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import RateLimitAlgorithm, RateLimitScope
from humangate_core.models.entities import ProjectAction, RateLimitRule
from humangate_core.rate_limits.backends.memory import InMemoryRateLimitBackend
from humangate_core.rate_limits.types import RateLimitBackend, RateLimitDecision
from humangate_core.schemas.admin import RateLimitRuleCreate, RateLimitRuleUpdate
from humangate_core.services.exceptions import ConflictError, NotFoundError, ValidationError


class RateLimitService:
    """Rate limit configuration and future runtime evaluation."""

    def __init__(self, session: AsyncSession, backend: RateLimitBackend | None = None) -> None:
        self.session = session
        self.backend = backend or InMemoryRateLimitBackend()

    async def list_rules(
        self,
        *,
        project_id: UUID | None = None,
        action_id: UUID | None = None,
    ) -> Sequence[RateLimitRule]:
        stmt = select(RateLimitRule).order_by(RateLimitRule.priority, RateLimitRule.created_at.desc())
        if project_id is not None:
            stmt = stmt.where(RateLimitRule.project_id == project_id)
        if action_id is not None:
            stmt = stmt.where(RateLimitRule.action_id == action_id)
        result = await self.session.scalars(stmt)
        return result.all()

    async def create_rule(
        self,
        *,
        project_id: UUID,
        data: RateLimitRuleCreate,
        action_id: UUID | None = None,
    ) -> RateLimitRule:
        scope, algorithm = self._validate_rule_values(data.scope, data.algorithm)
        rule = RateLimitRule(
            project_id=project_id,
            action_id=action_id,
            name=data.name,
            scope=scope,
            algorithm=algorithm,
            limit=data.limit,
            window_seconds=data.window_seconds,
            burst_size=data.burst_size,
            priority=data.priority,
        )
        self.session.add(rule)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("Rate limit rule conflicts with existing data.") from exc
        return rule

    async def create_action_rule(self, action_id: UUID, data: RateLimitRuleCreate) -> RateLimitRule:
        action = await self.session.get(ProjectAction, action_id)
        if action is None:
            raise NotFoundError("Action was not found.", action_id=str(action_id))
        return await self.create_rule(project_id=action.project_id, action_id=action_id, data=data)

    async def update_rule(self, rule_id: UUID, data: RateLimitRuleUpdate) -> RateLimitRule:
        rule = await self.get_rule(rule_id)
        update_data = data.model_dump(exclude_unset=True)
        if "scope" in update_data and update_data["scope"] is not None:
            try:
                update_data["scope"] = RateLimitScope(update_data["scope"])
            except ValueError as exc:
                raise ValidationError("Invalid rate-limit scope.", scope=str(update_data["scope"])) from exc
        if "algorithm" in update_data and update_data["algorithm"] is not None:
            try:
                update_data["algorithm"] = RateLimitAlgorithm(update_data["algorithm"])
            except ValueError as exc:
                raise ValidationError(
                    "Invalid rate-limit algorithm.",
                    algorithm=str(update_data["algorithm"]),
                ) from exc
        for field, value in update_data.items():
            setattr(rule, field, value)
        await self.session.flush()
        return rule

    async def delete_rule(self, rule_id: UUID) -> None:
        rule = await self.get_rule(rule_id)
        await self.session.delete(rule)
        await self.session.flush()

    async def get_rule(self, rule_id: UUID) -> RateLimitRule:
        rule = await self.session.get(RateLimitRule, rule_id)
        if rule is None:
            raise NotFoundError("Rate limit rule was not found.", rule_id=str(rule_id))
        return rule

    async def check_and_consume(
        self,
        *,
        project_id: UUID,
        action_id: UUID | None,
        identities: dict[str, str | None],
    ) -> RateLimitDecision:
        rules = await self.runtime_rules(project_id=project_id, action_id=action_id)
        for rule in rules:
            identity = self._identity_for_scope(rule.scope, identities)
            if identity is None:
                continue
            key = self._runtime_key(project_id=project_id, rule=rule, identity=identity)
            decision = await self.backend.check_and_consume(
                key=key,
                limit=rule.limit,
                window_seconds=rule.window_seconds,
                algorithm=rule.algorithm.value,
                burst_size=rule.burst_size,
            )
            decision.rule_id = str(rule.id)
            decision.rule_name = rule.name
            if not decision.allowed:
                return decision
        return RateLimitDecision(
            allowed=True,
            key="",
            limit=0,
            remaining=0,
        )

    async def runtime_rules(
        self,
        *,
        project_id: UUID,
        action_id: UUID | None,
    ) -> Sequence[RateLimitRule]:
        stmt = (
            select(RateLimitRule)
            .where(
                RateLimitRule.project_id == project_id,
                RateLimitRule.enabled.is_(True),
            )
            .order_by(RateLimitRule.priority, RateLimitRule.created_at.desc())
        )
        if action_id is not None:
            stmt = stmt.where(or_(RateLimitRule.action_id.is_(None), RateLimitRule.action_id == action_id))
        else:
            stmt = stmt.where(RateLimitRule.action_id.is_(None))
        result = await self.session.scalars(stmt)
        return result.all()

    def _validate_rule_values(
        self,
        scope: str,
        algorithm: str,
    ) -> tuple[RateLimitScope, RateLimitAlgorithm]:
        try:
            parsed_scope = RateLimitScope(scope)
        except ValueError as exc:
            raise ValidationError("Invalid rate-limit scope.", scope=scope) from exc
        try:
            parsed_algorithm = RateLimitAlgorithm(algorithm)
        except ValueError as exc:
            raise ValidationError("Invalid rate-limit algorithm.", algorithm=algorithm) from exc
        return parsed_scope, parsed_algorithm

    def _identity_for_scope(
        self,
        scope: RateLimitScope,
        identities: dict[str, str | None],
    ) -> str | None:
        scope_value = scope.value if hasattr(scope, "value") else str(scope)
        parts_by_scope = {
            RateLimitScope.ip.value: ["ip"],
            RateLimitScope.session.value: ["session"],
            RateLimitScope.user.value: ["user"],
            RateLimitScope.email.value: ["email"],
            RateLimitScope.domain.value: ["domain"],
            RateLimitScope.site_key.value: ["site_key"],
            RateLimitScope.action.value: ["action"],
            RateLimitScope.ip_action.value: ["ip", "action"],
            RateLimitScope.user_action.value: ["user", "action"],
            RateLimitScope.domain_action.value: ["domain", "action"],
            RateLimitScope.site_key_action.value: ["site_key", "action"],
        }
        keys = parts_by_scope.get(scope_value)
        if not keys:
            return None
        values = [identities.get(key) for key in keys]
        if any(value is None or value == "" for value in values):
            return None
        return ":".join(str(value) for value in values)

    def _runtime_key(self, *, project_id: UUID, rule: RateLimitRule, identity: str) -> str:
        return f"humangate:rl:{project_id}:{rule.id}:{identity}"
