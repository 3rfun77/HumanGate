from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from ipaddress import ip_address, ip_network
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import IPRuleMode, IPRuleType
from humangate_core.models.entities import IPRule, ProjectAction
from humangate_core.schemas.admin import IPRuleCreate, IPRuleUpdate
from humangate_core.services.exceptions import ConflictError, NotFoundError, ValidationError
from humangate_core.services.validators import validate_cidr


class IPRuleService:
    """CIDR whitelist/blocklist configuration and evaluation."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_rules(
        self,
        *,
        project_id: UUID,
        action_id: UUID | None = None,
    ) -> Sequence[IPRule]:
        stmt = (
            select(IPRule)
            .where(IPRule.project_id == project_id)
            .order_by(IPRule.priority, IPRule.created_at.desc())
        )
        if action_id is not None:
            stmt = stmt.where(IPRule.action_id == action_id)
        result = await self.session.scalars(stmt)
        return result.all()

    async def create_rule(
        self,
        *,
        project_id: UUID,
        data: IPRuleCreate,
        action_id: UUID | None = None,
    ) -> IPRule:
        try:
            cidr = validate_cidr(data.cidr)
        except ValueError as exc:
            raise ValidationError(str(exc), cidr=data.cidr) from exc

        if action_id is not None:
            action = await self.session.get(ProjectAction, action_id)
            if action is None or action.project_id != project_id:
                raise NotFoundError("Action was not found for this project.", action_id=str(action_id))

        rule_type, mode = self._validate_rule_values(data.rule_type, data.mode)
        rule = IPRule(
            project_id=project_id,
            action_id=action_id,
            name=data.name,
            cidr=cidr,
            rule_type=rule_type,
            mode=mode,
            priority=data.priority,
            expires_at=data.expires_at,
            enabled=data.enabled,
        )
        self.session.add(rule)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("IP rule conflicts with existing data.") from exc
        return rule

    async def update_rule(self, rule_id: UUID, data: IPRuleUpdate) -> IPRule:
        rule = await self.get_rule(rule_id)
        update_data = data.model_dump(exclude_unset=True)
        if "cidr" in update_data and update_data["cidr"] is not None:
            try:
                update_data["cidr"] = validate_cidr(update_data["cidr"])
            except ValueError as exc:
                raise ValidationError(str(exc), cidr=str(update_data["cidr"])) from exc
        if "rule_type" in update_data and update_data["rule_type"] is not None:
            try:
                update_data["rule_type"] = IPRuleType(update_data["rule_type"])
            except ValueError as exc:
                raise ValidationError("Invalid IP rule type.", rule_type=str(update_data["rule_type"])) from exc
        if "mode" in update_data and update_data["mode"] is not None:
            try:
                update_data["mode"] = IPRuleMode(update_data["mode"])
            except ValueError as exc:
                raise ValidationError("Invalid IP rule mode.", mode=str(update_data["mode"])) from exc
        for field, value in update_data.items():
            setattr(rule, field, value)
        await self.session.flush()
        return rule

    async def delete_rule(self, rule_id: UUID) -> None:
        rule = await self.get_rule(rule_id)
        await self.session.delete(rule)
        await self.session.flush()

    async def get_rule(self, rule_id: UUID) -> IPRule:
        rule = await self.session.get(IPRule, rule_id)
        if rule is None:
            raise NotFoundError("IP rule was not found.", rule_id=str(rule_id))
        return rule

    async def evaluate(
        self,
        *,
        project_id: UUID,
        remote_ip: str,
        action_id: UUID | None = None,
    ) -> IPRule | None:
        address = ip_address(remote_ip)
        now = datetime.now(timezone.utc)
        stmt = (
            select(IPRule)
            .where(
                IPRule.project_id == project_id,
                IPRule.enabled.is_(True),
                or_(IPRule.expires_at.is_(None), IPRule.expires_at > now),
            )
            .order_by(IPRule.priority, IPRule.created_at.desc())
        )
        if action_id is not None:
            stmt = stmt.where(or_(IPRule.action_id.is_(None), IPRule.action_id == action_id))
        result = await self.session.scalars(stmt)
        for rule in result.all():
            if address in ip_network(rule.cidr, strict=False):
                return rule
        return None

    def _validate_rule_values(self, rule_type: str, mode: str) -> tuple[IPRuleType, IPRuleMode]:
        try:
            parsed_type = IPRuleType(rule_type)
        except ValueError as exc:
            raise ValidationError("Invalid IP rule type.", rule_type=rule_type) from exc
        try:
            parsed_mode = IPRuleMode(mode)
        except ValueError as exc:
            raise ValidationError("Invalid IP rule mode.", mode=mode) from exc
        return parsed_type, parsed_mode
