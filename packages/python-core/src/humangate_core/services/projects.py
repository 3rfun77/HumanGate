from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import ProjectStatus
from humangate_core.models.entities import Project
from humangate_core.schemas.admin import ProjectCreate, ProjectUpdate
from humangate_core.services.exceptions import ConflictError, NotFoundError, ValidationError
from humangate_core.services.keys import KeyService


class ProjectService:
    """Project lifecycle and key rotation orchestration."""

    def __init__(self, session: AsyncSession, key_service: KeyService | None = None) -> None:
        self.session = session
        self.key_service = key_service or KeyService()

    async def create_project(self, owner_id: UUID, data: ProjectCreate) -> tuple[Project, str]:
        secret_key = self.key_service.generate_secret_key()
        project = Project(
            owner_id=owner_id,
            name=data.name,
            slug=data.slug,
            site_key=self.key_service.generate_site_key(),
            secret_key_hash=self.key_service.hash_secret_key(secret_key),
            unknown_action_policy=data.unknown_action_policy,
            default_action_template=data.default_action_template,
        )
        self.session.add(project)
        await self._flush_or_conflict("Project slug or site key already exists.")
        return project, secret_key

    async def update_project(self, project_id: UUID, data: ProjectUpdate) -> Project:
        project = await self.get_project(project_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(project, field, value)
        await self._flush_or_conflict("Project update conflicts with an existing project.")
        return project

    async def delete_project(self, project_id: UUID) -> Project:
        project = await self.get_project(project_id)
        project.status = ProjectStatus.deleted
        await self.session.flush()
        return project

    async def enable_project(self, project_id: UUID) -> Project:
        project = await self.get_project(project_id)
        project.status = ProjectStatus.active
        await self.session.flush()
        return project

    async def disable_project(self, project_id: UUID) -> Project:
        project = await self.get_project(project_id)
        project.status = ProjectStatus.disabled
        await self.session.flush()
        return project

    async def rotate_keys(self, project_id: UUID) -> tuple[Project, str]:
        project = await self.get_project(project_id)
        secret_key, secret_key_hash = self.key_service.rotate_secret_key()
        project.site_key = self.key_service.generate_site_key()
        project.secret_key_hash = secret_key_hash
        await self._flush_or_conflict("Generated site key already exists. Retry key rotation.")
        return project, secret_key

    async def rotate_secret_key(self, project_id: UUID) -> tuple[Project, str]:
        project = await self.get_project(project_id)
        secret_key, secret_key_hash = self.key_service.rotate_secret_key()
        project.secret_key_hash = secret_key_hash
        await self.session.flush()
        return project, secret_key

    async def get_project(self, project_id: UUID) -> Project:
        project = await self.session.get(Project, project_id)
        if project is None or project.status == ProjectStatus.deleted:
            raise NotFoundError("Project was not found.", project_id=str(project_id))
        return project

    async def get_project_by_site_key(self, site_key: str) -> Project:
        stmt = select(Project).where(Project.site_key == site_key, Project.status == ProjectStatus.active)
        project = await self.session.scalar(stmt)
        if project is None:
            raise NotFoundError("Project was not found for site key.")
        return project

    async def list_projects(self, owner_id: UUID | None = None) -> Sequence[Project]:
        stmt = select(Project).where(Project.status != ProjectStatus.deleted).order_by(Project.created_at.desc())
        if owner_id is not None:
            stmt = stmt.where(Project.owner_id == owner_id)
        result = await self.session.scalars(stmt)
        return result.all()

    async def _flush_or_conflict(self, message: str) -> None:
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError(message) from exc
