from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import (
    CaptchaType,
    Difficulty,
    UnknownActionPolicy,
)
from humangate_core.models.entities import ActionTemplate, Project, ProjectAction, RateLimitRule
from humangate_core.schemas.admin import ActionCreate, ActionUpdate
from humangate_core.services.exceptions import ConflictError, DisabledError, NotFoundError, ValidationError
from humangate_core.services.validators import normalize_action_name


class ActionService:
    """Action templates, project actions, and unknown-action policy."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_action(self, project_id: UUID, data: ActionCreate) -> ProjectAction:
        name = self._validate_action(data.name)
        template = None
        if data.based_on_template_id is not None:
            try:
                template_id = UUID(data.based_on_template_id)
            except ValueError as exc:
                raise ValidationError("Action template ID must be a valid UUID.") from exc
            template = await self.session.get(ActionTemplate, template_id)
            if template is None:
                raise NotFoundError("Action template was not found.")

        config = dict(template.default_config_json) if template else {}
        config.update(data.config_json)
        action = ProjectAction(
            project_id=project_id,
            name=name,
            display_name=data.display_name,
            description=data.description,
            based_on_template_id=template.id if template else None,
            config_json=config,
            token_ttl_seconds=int(config.get("token_ttl_seconds", 120)),
            risk_threshold=float(config.get("risk_threshold", 0.5)),
            captcha_type=CaptchaType(config.get("captcha_type", CaptchaType.text_image.value)),
            fallback_captcha_type=CaptchaType(config.get("fallback_captcha_type", CaptchaType.math.value)),
            difficulty=Difficulty(config.get("difficulty", Difficulty.medium.value)),
        )
        self.session.add(action)
        await self._flush_or_conflict("Action already exists for this project.")
        await self._create_template_rate_limits(action, config)
        return action

    async def clone_action_from_template(
        self,
        project_id: UUID,
        *,
        action_name: str,
        template_name: str,
        display_name: str | None = None,
    ) -> ProjectAction:
        template = await self.session.scalar(
            select(ActionTemplate).where(ActionTemplate.name == template_name)
        )
        if template is None:
            raise NotFoundError("Action template was not found.", template=template_name)
        return await self.create_action(
            project_id,
            ActionCreate(
                name=action_name,
                display_name=display_name or template.display_name,
                description=template.description,
                based_on_template_id=str(template.id),
                config_json={},
            ),
        )

    async def update_action(self, action_id: UUID, data: ActionUpdate) -> ProjectAction:
        action = await self.get_action(action_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if field == "config_json" and value is not None:
                action.config_json = {**action.config_json, **value}
            elif field in {"captcha_type", "fallback_captcha_type"} and value is not None:
                try:
                    setattr(action, field, CaptchaType(value))
                except ValueError as exc:
                    raise ValidationError("Invalid CAPTCHA type.", value=value) from exc
            elif field == "difficulty" and value is not None:
                try:
                    action.difficulty = Difficulty(value)
                except ValueError as exc:
                    raise ValidationError("Invalid difficulty.", value=value) from exc
            elif value is not None:
                setattr(action, field, value)
        await self.session.flush()
        return action

    async def delete_action(self, action_id: UUID) -> None:
        action = await self.get_action(action_id)
        await self.session.delete(action)
        await self.session.flush()

    async def enable_action(self, action_id: UUID) -> ProjectAction:
        action = await self.get_action(action_id)
        action.enabled = True
        await self.session.flush()
        return action

    async def disable_action(self, action_id: UUID) -> ProjectAction:
        action = await self.get_action(action_id)
        action.enabled = False
        await self.session.flush()
        return action

    async def get_action(self, action_id: UUID) -> ProjectAction:
        action = await self.session.get(ProjectAction, action_id)
        if action is None:
            raise NotFoundError("Action was not found.", action_id=str(action_id))
        return action

    async def get_action_config(self, project_id: UUID, action: str) -> ProjectAction:
        name = self._validate_action(action)
        stmt = select(ProjectAction).where(
            ProjectAction.project_id == project_id,
            ProjectAction.name == name,
        )
        item = await self.session.scalar(stmt)
        if item is None:
            return await self.resolve_unknown_action(project_id, name)
        if not item.enabled:
            raise DisabledError("Action is disabled.", action=name)
        return item

    async def list_project_actions(self, project_id: UUID) -> Sequence[ProjectAction]:
        stmt = select(ProjectAction).where(ProjectAction.project_id == project_id).order_by(ProjectAction.name)
        result = await self.session.scalars(stmt)
        return result.all()

    async def resolve_unknown_action(self, project_id: UUID, action: str) -> ProjectAction:
        project = await self.session.get(Project, project_id)
        if project is None:
            raise NotFoundError("Project was not found.", project_id=str(project_id))
        if project.unknown_action_policy == UnknownActionPolicy.strict:
            raise NotFoundError("Unknown action.", action=action)

        if project.unknown_action_policy == UnknownActionPolicy.auto_create:
            return await self.clone_action_from_template(
                project_id,
                action_name=action,
                template_name=project.default_action_template,
                display_name=action.replace("_", " ").replace(".", " ").title(),
            )

        template = await self.session.scalar(
            select(ActionTemplate).where(ActionTemplate.name == project.default_action_template)
        )
        if template is None:
            raise NotFoundError("Default action template was not found.", template=project.default_action_template)
        config = template.default_config_json
        return ProjectAction(
            project_id=project_id,
            name=action,
            display_name=action,
            enabled=True,
            config_json=config,
            token_ttl_seconds=int(config.get("token_ttl_seconds", 120)),
            risk_threshold=float(config.get("risk_threshold", 0.5)),
            captcha_type=CaptchaType(config.get("captcha_type", CaptchaType.text_image.value)),
            fallback_captcha_type=CaptchaType(config.get("fallback_captcha_type", CaptchaType.math.value)),
            difficulty=Difficulty(config.get("difficulty", Difficulty.medium.value)),
        )

    def _validate_action(self, action: str) -> str:
        try:
            return normalize_action_name(action)
        except ValueError as exc:
            raise ValidationError(str(exc), action=action) from exc

    async def _create_template_rate_limits(self, action: ProjectAction, config: dict[str, object]) -> None:
        for rule in config.get("rate_limits", []):
            if not isinstance(rule, dict):
                continue
            self.session.add(
                RateLimitRule(
                    project_id=action.project_id,
                    action_id=action.id,
                    name=str(rule["name"]),
                    scope=rule["scope"],
                    algorithm=rule["algorithm"],
                    limit=int(rule["limit"]),
                    window_seconds=int(rule["window_seconds"]),
                    burst_size=int(rule["burst_size"]) if rule.get("burst_size") else None,
                    priority=int(rule.get("priority", 100)),
                )
            )
        await self.session.flush()

    async def _flush_or_conflict(self, message: str) -> None:
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError(message) from exc
