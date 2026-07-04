from __future__ import annotations

from datetime import datetime
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_api.api.admin_security import (
    auth_error_to_http,
    ensure_action_access,
    ensure_domain_access,
    ensure_ip_rule_access,
    ensure_project_access,
    ensure_rate_limit_access,
    get_current_admin_user,
    require_owner_admin_user,
    require_write_admin_user,
)
from humangate_api.core.config import get_settings
from humangate_api.db.session import get_session
from humangate_core.domain.enums import UserRole
from humangate_core.models.entities import AdminSession, User
from humangate_core.schemas.admin import (
    ActionCreate,
    ActionAnalyticsRead,
    ActionRead,
    ActionTemplateRead,
    ActionUpdate,
    AdminLoginRequest,
    AdminLoginResponse,
    AdminLogoutResponse,
    AdminSessionRead,
    AdminUserCreate,
    AdminUserRead,
    AdminUserUpdate,
    AnalyticsSummary,
    DomainCreate,
    DomainRead,
    IPRuleCreate,
    IPRuleRead,
    IPRuleUpdate,
    KeyRotationResponse,
    ProjectCreate,
    ProjectCreatedResponse,
    ProjectRead,
    ProjectUpdate,
    RateLimitRuleCreate,
    RateLimitRuleRead,
    RateLimitRuleUpdate,
    SecurityLogRead,
    VerificationLogRead,
)
from humangate_core.services.admin_auth import AdminAuthService
from humangate_core.services.admin_users import AdminUserService
from humangate_core.services.action_templates import ActionTemplateService
from humangate_core.services.actions import ActionService
from humangate_core.services.analytics import AnalyticsService
from humangate_core.services.domains import DomainService
from humangate_core.services.exceptions import ServiceError
from humangate_core.services.ip_rules import IPRuleService
from humangate_core.services.projects import ProjectService
from humangate_core.services.rate_limits import RateLimitService

router = APIRouter(tags=["admin"])


def remote_ip_from_request(request: Request) -> str | None:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    if request.client:
        return request.client.host
    return None


def service_error_to_http(error: ServiceError) -> HTTPException:
    return HTTPException(
        status_code=error.status_code,
        detail={
            "code": error.code,
            "message": error.message,
            "details": error.details,
        },
    )


def _bearer_token_from_request(request: Request) -> str:
    authorization = request.headers.get("authorization")
    if authorization is None:
        raise _auth_http_error("missing_token", "Bearer token is required.")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _auth_http_error("invalid_authorization_header", "Authorization must use Bearer token.")
    return token.strip()


def _auth_http_error(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "authentication_failed", "message": message, "details": {"error_code": code}},
        headers={"WWW-Authenticate": "Bearer"},
    )


def _bad_request(error_code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"code": "validation_error", "message": message, "details": {"error_code": error_code}},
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


@router.post("/auth/login", response_model=AdminLoginResponse)
async def login(
    request: Request,
    payload: AdminLoginRequest,
    session: AsyncSession = Depends(get_session),
) -> AdminLoginResponse:
    settings = get_settings()
    service = AdminAuthService(
        session,
        signing_secret=settings.token_signing_secret,
        token_ttl_seconds=settings.admin_token_ttl_seconds,
        privacy_salt=settings.privacy_salt,
    )
    try:
        user = await service.authenticate(email=payload.email, password=payload.password)
        access_token, admin_session = await service.create_session_token(
            user,
            remote_ip=remote_ip_from_request(request),
            user_agent=request.headers.get("user-agent"),
        )
        await session.commit()
    except ServiceError as exc:
        raise auth_error_to_http(exc) from exc
    return AdminLoginResponse(
        access_token=access_token,
        expires_in_seconds=settings.admin_token_ttl_seconds,
        session_id=admin_session.id,
        user=AdminUserRead.model_validate(user),
    )


@router.post("/auth/logout", response_model=AdminLogoutResponse)
async def logout(
    request: Request,
    _current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> AdminLogoutResponse:
    settings = get_settings()
    service = AdminAuthService(
        session,
        signing_secret=settings.token_signing_secret,
        token_ttl_seconds=settings.admin_token_ttl_seconds,
        privacy_salt=settings.privacy_salt,
    )
    try:
        await service.revoke_token(_bearer_token_from_request(request))
        await session.commit()
    except ServiceError as exc:
        raise auth_error_to_http(exc) from exc
    return AdminLogoutResponse(revoked=True)


@router.get("/auth/sessions", response_model=List[AdminSessionRead])
async def list_admin_sessions(
    user_id: UUID | None = None,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[AdminSessionRead]:
    if user_id is not None and current_user.role not in {UserRole.owner, UserRole.admin}:
        raise _forbidden("owner_admin_role_required", "Owner or admin role is required.")

    service = AdminAuthService(
        session,
        signing_secret=get_settings().token_signing_secret,
    )
    sessions = await service.list_sessions(user_id=user_id or current_user.id)
    return [AdminSessionRead.model_validate(admin_session) for admin_session in sessions]


@router.post("/auth/sessions/{session_id}/revoke", response_model=AdminLogoutResponse)
async def revoke_admin_session(
    session_id: UUID,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> AdminLogoutResponse:
    admin_session = await session.get(AdminSession, session_id)
    if admin_session is None:
        raise _not_found("admin_session_not_found", "Admin session was not found.")
    if admin_session.user_id != current_user.id and current_user.role not in {UserRole.owner, UserRole.admin}:
        raise _forbidden("owner_admin_role_required", "Owner or admin role is required.")

    service = AdminAuthService(
        session,
        signing_secret=get_settings().token_signing_secret,
    )
    try:
        await service.revoke_session(session_id)
        await session.commit()
    except ServiceError as exc:
        raise auth_error_to_http(exc) from exc
    return AdminLogoutResponse(revoked=True)


@router.get("/users", response_model=List[AdminUserRead])
async def list_admin_users(
    _current_user: User = Depends(require_owner_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[AdminUserRead]:
    service = AdminUserService(session)
    users = await service.list_users()
    return [AdminUserRead.model_validate(user) for user in users]


@router.post("/users", response_model=AdminUserRead, status_code=status.HTTP_201_CREATED)
async def create_admin_user(
    payload: AdminUserCreate,
    _current_user: User = Depends(require_owner_admin_user),
    session: AsyncSession = Depends(get_session),
) -> AdminUserRead:
    service = AdminUserService(session)
    try:
        user = await service.create_user(payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return AdminUserRead.model_validate(user)


@router.get("/users/{user_id}", response_model=AdminUserRead)
async def get_admin_user(
    user_id: UUID,
    _current_user: User = Depends(require_owner_admin_user),
    session: AsyncSession = Depends(get_session),
) -> AdminUserRead:
    service = AdminUserService(session)
    try:
        user = await service.get_user(user_id)
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return AdminUserRead.model_validate(user)


@router.patch("/users/{user_id}", response_model=AdminUserRead)
async def update_admin_user(
    user_id: UUID,
    payload: AdminUserUpdate,
    current_user: User = Depends(require_owner_admin_user),
    session: AsyncSession = Depends(get_session),
) -> AdminUserRead:
    if user_id == current_user.id and payload.is_active is False:
        raise _bad_request("cannot_disable_self", "You cannot disable your own admin account.")

    service = AdminUserService(session)
    try:
        user = await service.update_user(user_id, payload)
        if payload.is_active is False:
            await AdminAuthService(
                session,
                signing_secret=get_settings().token_signing_secret,
            ).revoke_user_sessions(user_id)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return AdminUserRead.model_validate(user)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_admin_user(
    user_id: UUID,
    current_user: User = Depends(require_owner_admin_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    if user_id == current_user.id:
        raise _bad_request("cannot_disable_self", "You cannot disable your own admin account.")

    service = AdminUserService(session)
    try:
        await service.deactivate_user(user_id)
        await AdminAuthService(
            session,
            signing_secret=get_settings().token_signing_secret,
        ).revoke_user_sessions(user_id)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/projects", response_model=List[ProjectRead])
async def list_projects(
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[ProjectRead]:
    service = ProjectService(session)
    current_role = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    owner_id = None if current_role == "admin" else current_user.id
    projects = await service.list_projects(owner_id=owner_id)
    return [ProjectRead.model_validate(project) for project in projects]


@router.post("/projects", response_model=ProjectCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectCreatedResponse:
    service = ProjectService(session)
    try:
        project, secret_key = await service.create_project(owner_id=current_user.id, data=payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return ProjectCreatedResponse(project=ProjectRead.model_validate(project), secret_key=secret_key)


@router.get("/projects/{project_id}", response_model=ProjectRead)
async def get_project(
    project_id: UUID,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectRead:
    service = ProjectService(session)
    try:
        await ensure_project_access(project_id=project_id, user=current_user, session=session)
        project = await service.get_project(project_id)
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return ProjectRead.model_validate(project)


@router.patch("/projects/{project_id}", response_model=ProjectRead)
async def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectRead:
    service = ProjectService(session)
    try:
        await ensure_project_access(project_id=project_id, user=current_user, session=session)
        project = await service.update_project(project_id, payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return ProjectRead.model_validate(project)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = ProjectService(session)
    try:
        await ensure_project_access(project_id=project_id, user=current_user, session=session)
        await service.delete_project(project_id)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/projects/{project_id}/keys/rotate", response_model=KeyRotationResponse)
async def rotate_project_keys(
    project_id: UUID,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> KeyRotationResponse:
    service = ProjectService(session)
    try:
        await ensure_project_access(project_id=project_id, user=current_user, session=session)
        project, secret_key = await service.rotate_keys(project_id)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return KeyRotationResponse(project=ProjectRead.model_validate(project), secret_key=secret_key)


@router.get("/projects/{project_id}/domains", response_model=List[DomainRead])
async def list_domains(
    project_id: UUID,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[DomainRead]:
    await ensure_project_access(project_id=project_id, user=current_user, session=session)
    service = DomainService(session)
    domains = await service.list_domains(project_id)
    return [DomainRead.model_validate(domain) for domain in domains]


@router.post("/projects/{project_id}/domains", response_model=DomainRead, status_code=status.HTTP_201_CREATED)
async def add_domain(
    project_id: UUID,
    payload: DomainCreate,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> DomainRead:
    service = DomainService(session)
    try:
        await ensure_project_access(project_id=project_id, user=current_user, session=session)
        domain = await service.add_domain(project_id, payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return DomainRead.model_validate(domain)


@router.delete("/domains/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_domain(
    domain_id: UUID,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = DomainService(session)
    try:
        await ensure_domain_access(domain_id=domain_id, user=current_user, session=session)
        await service.remove_domain(domain_id)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/action-templates", response_model=List[ActionTemplateRead])
async def list_action_templates(
    _current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[ActionTemplateRead]:
    service = ActionTemplateService(session)
    templates = await service.list_default_templates()
    return [ActionTemplateRead.model_validate(template) for template in templates]


@router.post("/action-templates/seed")
async def seed_action_templates(
    _current_user: User = Depends(require_owner_admin_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, int]:
    service = ActionTemplateService(session)
    try:
        created = await service.seed_default_templates()
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return {"created": created}


@router.get("/projects/{project_id}/actions", response_model=List[ActionRead])
async def list_project_actions(
    project_id: UUID,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[ActionRead]:
    await ensure_project_access(project_id=project_id, user=current_user, session=session)
    service = ActionService(session)
    actions = await service.list_project_actions(project_id)
    return [ActionRead.model_validate(action) for action in actions]


@router.post("/projects/{project_id}/actions", response_model=ActionRead, status_code=status.HTTP_201_CREATED)
async def create_action(
    project_id: UUID,
    payload: ActionCreate,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> ActionRead:
    service = ActionService(session)
    try:
        await ensure_project_access(project_id=project_id, user=current_user, session=session)
        action = await service.create_action(project_id, payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return ActionRead.model_validate(action)


@router.get("/actions/{action_id}", response_model=ActionRead)
async def get_action(
    action_id: UUID,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> ActionRead:
    service = ActionService(session)
    try:
        await ensure_action_access(action_id=action_id, user=current_user, session=session)
        action = await service.get_action(action_id)
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return ActionRead.model_validate(action)


@router.patch("/actions/{action_id}", response_model=ActionRead)
async def update_action(
    action_id: UUID,
    payload: ActionUpdate,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> ActionRead:
    service = ActionService(session)
    try:
        await ensure_action_access(action_id=action_id, user=current_user, session=session)
        action = await service.update_action(action_id, payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return ActionRead.model_validate(action)


@router.delete("/actions/{action_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_action(
    action_id: UUID,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = ActionService(session)
    try:
        await ensure_action_access(action_id=action_id, user=current_user, session=session)
        await service.delete_action(action_id)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/actions/{action_id}/rate-limits", response_model=List[RateLimitRuleRead])
async def list_action_rate_limits(
    action_id: UUID,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[RateLimitRuleRead]:
    await ensure_action_access(action_id=action_id, user=current_user, session=session)
    service = RateLimitService(session)
    rules = await service.list_rules(action_id=action_id)
    return [RateLimitRuleRead.model_validate(rule) for rule in rules]


@router.post(
    "/actions/{action_id}/rate-limits",
    response_model=RateLimitRuleRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_action_rate_limit(
    action_id: UUID,
    payload: RateLimitRuleCreate,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> RateLimitRuleRead:
    service = RateLimitService(session)
    try:
        await ensure_action_access(action_id=action_id, user=current_user, session=session)
        rule = await service.create_action_rule(action_id, payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return RateLimitRuleRead.model_validate(rule)


@router.patch("/rate-limits/{rule_id}", response_model=RateLimitRuleRead)
async def update_rate_limit(
    rule_id: UUID,
    payload: RateLimitRuleUpdate,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> RateLimitRuleRead:
    service = RateLimitService(session)
    try:
        await ensure_rate_limit_access(rule_id=rule_id, user=current_user, session=session)
        rule = await service.update_rule(rule_id, payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return RateLimitRuleRead.model_validate(rule)


@router.delete("/rate-limits/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rate_limit(
    rule_id: UUID,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = RateLimitService(session)
    try:
        await ensure_rate_limit_access(rule_id=rule_id, user=current_user, session=session)
        await service.delete_rule(rule_id)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/projects/{project_id}/ip-rules", response_model=List[IPRuleRead])
async def list_ip_rules(
    project_id: UUID,
    action_id: UUID | None = None,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[IPRuleRead]:
    await ensure_project_access(project_id=project_id, user=current_user, session=session)
    if action_id is not None:
        action = await ensure_action_access(action_id=action_id, user=current_user, session=session)
        if action.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "validation_error",
                    "message": "Action does not belong to project.",
                    "details": {"error_code": "invalid_action"},
                },
            )
    service = IPRuleService(session)
    rules = await service.list_rules(project_id=project_id, action_id=action_id)
    return [IPRuleRead.model_validate(rule) for rule in rules]


@router.post("/projects/{project_id}/ip-rules", response_model=IPRuleRead, status_code=status.HTTP_201_CREATED)
async def create_ip_rule(
    project_id: UUID,
    payload: IPRuleCreate,
    action_id: UUID | None = None,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> IPRuleRead:
    service = IPRuleService(session)
    try:
        await ensure_project_access(project_id=project_id, user=current_user, session=session)
        if action_id is not None:
            action = await ensure_action_access(action_id=action_id, user=current_user, session=session)
            if action.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "code": "validation_error",
                        "message": "Action does not belong to project.",
                        "details": {"error_code": "invalid_action"},
                    },
                )
        rule = await service.create_rule(project_id=project_id, action_id=action_id, data=payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return IPRuleRead.model_validate(rule)


@router.patch("/ip-rules/{rule_id}", response_model=IPRuleRead)
async def update_ip_rule(
    rule_id: UUID,
    payload: IPRuleUpdate,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> IPRuleRead:
    service = IPRuleService(session)
    try:
        await ensure_ip_rule_access(rule_id=rule_id, user=current_user, session=session)
        rule = await service.update_rule(rule_id, payload)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return IPRuleRead.model_validate(rule)


@router.delete("/ip-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ip_rule(
    rule_id: UUID,
    current_user: User = Depends(require_write_admin_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = IPRuleService(session)
    try:
        await ensure_ip_rule_access(rule_id=rule_id, user=current_user, session=session)
        await service.delete_rule(rule_id)
        await session.commit()
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/projects/{project_id}/analytics/overview", response_model=AnalyticsSummary)
async def get_project_analytics_overview(
    project_id: UUID,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> AnalyticsSummary:
    await ensure_project_access(project_id=project_id, user=current_user, session=session)
    service = AnalyticsService(session)
    try:
        return await service.get_overview(
            project_id=project_id,
            period_start=period_start,
            period_end=period_end,
        )
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc


@router.get("/projects/{project_id}/analytics/actions", response_model=List[ActionAnalyticsRead])
async def get_project_action_analytics(
    project_id: UUID,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[ActionAnalyticsRead]:
    await ensure_project_access(project_id=project_id, user=current_user, session=session)
    service = AnalyticsService(session)
    try:
        return await service.get_action_summaries(
            project_id=project_id,
            period_start=period_start,
            period_end=period_end,
        )
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc


@router.get("/projects/{project_id}/logs/verifications", response_model=List[VerificationLogRead])
async def list_project_verification_logs(
    project_id: UUID,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
    action_id: UUID | None = None,
    success: bool | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[VerificationLogRead]:
    await ensure_project_access(project_id=project_id, user=current_user, session=session)
    await _ensure_optional_action_matches_project(
        project_id=project_id,
        action_id=action_id,
        current_user=current_user,
        session=session,
    )
    service = AnalyticsService(session)
    try:
        return await service.list_verification_logs(
            project_id=project_id,
            period_start=period_start,
            period_end=period_end,
            action_id=action_id,
            success=success,
            limit=limit,
            offset=offset,
        )
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc


@router.get("/projects/{project_id}/logs/security", response_model=List[SecurityLogRead])
async def list_project_security_logs(
    project_id: UUID,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
    action_id: UUID | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session),
) -> list[SecurityLogRead]:
    await ensure_project_access(project_id=project_id, user=current_user, session=session)
    await _ensure_optional_action_matches_project(
        project_id=project_id,
        action_id=action_id,
        current_user=current_user,
        session=session,
    )
    service = AnalyticsService(session)
    try:
        return await service.list_security_logs(
            project_id=project_id,
            period_start=period_start,
            period_end=period_end,
            action_id=action_id,
            limit=limit,
            offset=offset,
        )
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc


async def _ensure_optional_action_matches_project(
    *,
    project_id: UUID,
    action_id: UUID | None,
    current_user: User,
    session: AsyncSession,
) -> None:
    if action_id is None:
        return
    action = await ensure_action_access(action_id=action_id, user=current_user, session=session)
    if action.project_id != project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "validation_error",
                "message": "Action does not belong to project.",
                "details": {"error_code": "invalid_action"},
            },
        )
