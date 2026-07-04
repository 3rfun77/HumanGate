from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_core.domain.enums import ProjectStatus, UnknownActionPolicy, UserRole
from humangate_core.models.entities import Domain, Project, ProjectAction, User
from humangate_core.schemas.admin import DomainCreate, ProjectCreate
from humangate_core.security.passwords import hash_password
from humangate_core.services.action_templates import ActionTemplateService
from humangate_core.services.actions import ActionService
from humangate_core.services.domains import DomainService
from humangate_core.services.projects import ProjectService

DEFAULT_DEV_DOMAINS = ("example.test", "app.example.test")
DEFAULT_DEV_ACTIONS = (
    ("login", "login"),
    ("signup", "signup"),
    ("contact_form", "contact_form"),
    ("password_reset", "password_reset"),
    ("default_form", "default_form"),
)


@dataclass(frozen=True)
class SeededItem:
    name: str
    created: bool


@dataclass(frozen=True)
class DevelopmentSeedResult:
    templates_created: int
    user_id: str
    user_created: bool
    project_id: str
    project_created: bool
    project_name: str
    project_slug: str
    site_key: str
    secret_key: str | None
    domains: list[SeededItem] = field(default_factory=list)
    actions: list[SeededItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


async def seed_default_templates(session: AsyncSession) -> int:
    service = ActionTemplateService(session)
    return await service.seed_default_templates()


async def seed_development_project(
    session: AsyncSession,
    *,
    owner_email: str = "admin@localhost",
    owner_password: str = "humangate-dev-password",
    project_name: str = "HumanGate Local",
    project_slug: str = "local",
    domains: Sequence[str] | None = None,
    actions: Sequence[tuple[str, str]] | None = None,
    unknown_action_policy: UnknownActionPolicy = UnknownActionPolicy.auto_create,
) -> DevelopmentSeedResult:
    templates_created = await seed_default_templates(session)
    owner, user_created = await _ensure_owner(
        session,
        email=owner_email,
        password=owner_password,
    )
    project, secret_key, project_created = await _ensure_project(
        session,
        owner=owner,
        name=project_name,
        slug=project_slug,
        unknown_action_policy=unknown_action_policy,
    )

    domain_results = []
    for domain_name in domains or DEFAULT_DEV_DOMAINS:
        _, created = await _ensure_domain(session, project=project, domain=domain_name)
        domain_results.append(SeededItem(name=domain_name, created=created))

    action_results = []
    for action_name, template_name in actions or DEFAULT_DEV_ACTIONS:
        _, created = await _ensure_action(
            session,
            project=project,
            action_name=action_name,
            template_name=template_name,
        )
        action_results.append(SeededItem(name=action_name, created=created))

    warnings = []
    if not project_created:
        warnings.append(
            "Project already existed, so the original secret key cannot be shown. "
            "Rotate keys from the admin API if you need a new secret."
        )

    return DevelopmentSeedResult(
        templates_created=templates_created,
        user_id=str(owner.id),
        user_created=user_created,
        project_id=str(project.id),
        project_created=project_created,
        project_name=project.name,
        project_slug=project.slug,
        site_key=project.site_key,
        secret_key=secret_key,
        domains=domain_results,
        actions=action_results,
        warnings=warnings,
    )


async def _ensure_owner(
    session: AsyncSession,
    *,
    email: str,
    password: str,
) -> tuple[User, bool]:
    normalized_email = email.strip().lower()
    user = await session.scalar(select(User).where(User.email == normalized_email))
    if user is not None:
        return user, False

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        role=UserRole.owner,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    return user, True


async def _ensure_project(
    session: AsyncSession,
    *,
    owner: User,
    name: str,
    slug: str,
    unknown_action_policy: UnknownActionPolicy,
) -> tuple[Project, str | None, bool]:
    project = await session.scalar(
        select(Project).where(
            Project.owner_id == owner.id,
            Project.slug == slug,
            Project.status != ProjectStatus.deleted,
        )
    )
    if project is not None:
        return project, None, False

    service = ProjectService(session)
    project, secret_key = await service.create_project(
        owner.id,
        ProjectCreate(
            name=name,
            slug=slug,
            unknown_action_policy=unknown_action_policy.value,
            default_action_template="default_form",
        ),
    )
    return project, secret_key, True


async def _ensure_domain(
    session: AsyncSession,
    *,
    project: Project,
    domain: str,
) -> tuple[Domain, bool]:
    payload = DomainCreate(domain=domain, is_wildcard=domain.strip().startswith("*."))
    item = await session.scalar(
        select(Domain).where(
            Domain.project_id == project.id,
            Domain.domain == payload.domain,
        )
    )
    if item is not None:
        return item, False

    item = await DomainService(session).add_domain(project.id, payload)
    return item, True


async def _ensure_action(
    session: AsyncSession,
    *,
    project: Project,
    action_name: str,
    template_name: str,
) -> tuple[ProjectAction, bool]:
    item = await session.scalar(
        select(ProjectAction).where(
            ProjectAction.project_id == project.id,
            ProjectAction.name == action_name,
        )
    )
    if item is not None:
        return item, False

    item = await ActionService(session).clone_action_from_template(
        project.id,
        action_name=action_name,
        template_name=template_name,
    )
    return item, True
