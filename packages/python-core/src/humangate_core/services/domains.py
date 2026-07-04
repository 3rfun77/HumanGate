from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import DomainStatus
from humangate_core.models.entities import Domain
from humangate_core.schemas.admin import DomainCreate
from humangate_core.services.exceptions import ConflictError, NotFoundError, ValidationError
from humangate_core.services.validators import domain_matches_rule, normalize_domain


class DomainService:
    """Project domain validation including safe wildcard support."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_domain(self, project_id: UUID, data: DomainCreate) -> Domain:
        try:
            domain, inferred_wildcard = normalize_domain(data.domain)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        if data.is_wildcard and not domain.startswith("*."):
            domain = f"*.{domain}"
            inferred_wildcard = True

        item = Domain(
            project_id=project_id,
            domain=domain,
            is_wildcard=data.is_wildcard or inferred_wildcard,
            status=DomainStatus.active,
        )
        self.session.add(item)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("Domain already exists for this project.", domain=domain) from exc
        return item

    async def remove_domain(self, domain_id: UUID) -> None:
        domain = await self.session.get(Domain, domain_id)
        if domain is None:
            raise NotFoundError("Domain was not found.", domain_id=str(domain_id))
        await self.session.delete(domain)
        await self.session.flush()

    async def list_domains(self, project_id: UUID) -> Sequence[Domain]:
        stmt = select(Domain).where(Domain.project_id == project_id).order_by(Domain.created_at.desc())
        result = await self.session.scalars(stmt)
        return result.all()

    async def validate_domain(self, project_id: UUID, domain: str) -> bool:
        return await self.check_domain_allowlist(project_id, domain)

    async def check_domain_allowlist(self, project_id: UUID, domain: str) -> bool:
        try:
            normalized, _ = normalize_domain(domain)
        except ValueError:
            return False

        stmt = select(Domain).where(
            Domain.project_id == project_id,
            Domain.status == DomainStatus.active,
        )
        result = await self.session.scalars(stmt)
        return any(
            domain_matches_rule(normalized, item.domain, item.is_wildcard)
            for item in result.all()
        )
