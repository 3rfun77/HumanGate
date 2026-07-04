from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_api.core.config import get_settings
from humangate_api.db.session import get_session
from humangate_core.domain.enums import ProjectStatus, UserRole
from humangate_core.models.entities import Domain, IPRule, Project, ProjectAction, RateLimitRule, User
from humangate_core.services.admin_auth import AdminAuthService
from humangate_core.services.exceptions import ServiceError

WRITE_ROLES = {UserRole.owner, UserRole.admin, UserRole.developer}
OWNER_ADMIN_ROLES = {UserRole.owner, UserRole.admin}


def auth_error_to_http(error: ServiceError) -> HTTPException:
    headers = {"WWW-Authenticate": "Bearer"} if error.status_code == status.HTTP_401_UNAUTHORIZED else None
    return HTTPException(
        status_code=error.status_code,
        detail={
            "code": error.code,
            "message": error.message,
            "details": error.details,
        },
        headers=headers,
    )


async def get_current_admin_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_session),
) -> User:
    if authorization is None:
        raise _auth_http_error("missing_token", "Bearer token is required.")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _auth_http_error("invalid_authorization_header", "Authorization must use Bearer token.")

    settings = get_settings()
    service = AdminAuthService(
        session,
        signing_secret=settings.token_signing_secret,
        token_ttl_seconds=settings.admin_token_ttl_seconds,
        privacy_salt=settings.privacy_salt,
    )
    try:
        return await service.get_user_from_token(token.strip())
    except ServiceError as exc:
        raise auth_error_to_http(exc) from exc


async def require_write_admin_user(
    user: User = Depends(get_current_admin_user),
) -> User:
    if user.role not in WRITE_ROLES:
        raise _forbidden("write_role_required", "Admin write access is required.")
    return user


async def require_owner_admin_user(
    user: User = Depends(get_current_admin_user),
) -> User:
    if user.role not in OWNER_ADMIN_ROLES:
        raise _forbidden("owner_admin_role_required", "Owner or admin role is required.")
    return user


async def ensure_project_access(
    *,
    project_id: UUID,
    user: User,
    session: AsyncSession,
) -> Project:
    project = await session.get(Project, project_id)
    if project is None or project.status == ProjectStatus.deleted:
        raise _not_found("project_not_found", "Project was not found.")
    if not _can_access_project(user, project):
        raise _forbidden("project_forbidden", "You do not have access to this project.")
    return project


async def ensure_domain_access(
    *,
    domain_id: UUID,
    user: User,
    session: AsyncSession,
) -> Domain:
    domain = await session.get(Domain, domain_id)
    if domain is None:
        raise _not_found("domain_not_found", "Domain was not found.")
    await ensure_project_access(project_id=domain.project_id, user=user, session=session)
    return domain


async def ensure_action_access(
    *,
    action_id: UUID,
    user: User,
    session: AsyncSession,
) -> ProjectAction:
    action = await session.get(ProjectAction, action_id)
    if action is None:
        raise _not_found("action_not_found", "Action was not found.")
    await ensure_project_access(project_id=action.project_id, user=user, session=session)
    return action


async def ensure_rate_limit_access(
    *,
    rule_id: UUID,
    user: User,
    session: AsyncSession,
) -> RateLimitRule:
    rule = await session.get(RateLimitRule, rule_id)
    if rule is None:
        raise _not_found("rate_limit_not_found", "Rate limit rule was not found.")
    await ensure_project_access(project_id=rule.project_id, user=user, session=session)
    return rule


async def ensure_ip_rule_access(
    *,
    rule_id: UUID,
    user: User,
    session: AsyncSession,
) -> IPRule:
    rule = await session.get(IPRule, rule_id)
    if rule is None:
        raise _not_found("ip_rule_not_found", "IP rule was not found.")
    await ensure_project_access(project_id=rule.project_id, user=user, session=session)
    return rule


def _can_access_project(user: User, project: Project) -> bool:
    return user.role == UserRole.admin or project.owner_id == user.id


def _auth_http_error(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "authentication_failed", "message": message, "details": {"error_code": code}},
        headers={"WWW-Authenticate": "Bearer"},
    )


def _forbidden(error_code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"code": "forbidden", "message": message, "details": {"error_code": error_code}},
    )


def _not_found(error_code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "not_found", "message": message, "details": {"error_code": error_code}},
    )
