from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.defaults import DEFAULT_ACTION_TEMPLATES
from humangate_core.models.entities import ActionTemplate
from humangate_core.services.exceptions import ConflictError, NotFoundError


class ActionTemplateService:
    """System action template management."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_default_templates(self) -> Sequence[ActionTemplate]:
        stmt = select(ActionTemplate).where(ActionTemplate.is_system.is_(True)).order_by(ActionTemplate.name)
        result = await self.session.scalars(stmt)
        return result.all()

    async def get_template(self, name: str) -> ActionTemplate:
        stmt = select(ActionTemplate).where(ActionTemplate.name == name)
        template = await self.session.scalar(stmt)
        if template is None:
            raise NotFoundError("Action template was not found.", template=name)
        return template

    async def seed_default_templates(self) -> int:
        created = 0
        for item in DEFAULT_ACTION_TEMPLATES:
            existing = await self.session.scalar(
                select(ActionTemplate).where(ActionTemplate.name == item["name"])
            )
            if existing is not None:
                continue
            self.session.add(ActionTemplate(**item))
            created += 1
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("Action template seed conflicted with existing data.") from exc
        return created

    async def create_system_template(self, item: dict[str, object]) -> ActionTemplate:
        template = ActionTemplate(**item, is_system=True)
        self.session.add(template)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("Action template already exists.", name=str(item.get("name"))) from exc
        return template
