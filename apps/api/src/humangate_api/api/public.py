from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from humangate_api.core.config import get_settings
from humangate_api.core.rate_limits import get_rate_limit_backend
from humangate_api.db.session import get_session
from humangate_core.rate_limits.types import RateLimitBackend
from humangate_core.schemas.public import (
    ChallengeAnswerRequest,
    ChallengeAnswerResponse,
    ChallengeCreateRequest,
    ChallengeCreateResponse,
    VerifyRequest,
    VerifyResponse,
)
from humangate_core.services.challenges import ChallengeService
from humangate_core.services.exceptions import ServiceError
from humangate_core.services.tokens import TokenService
from humangate_core.services.verification import VerificationService

router = APIRouter(tags=["public"])


def get_token_service() -> TokenService:
    settings = get_settings()
    return TokenService(
        signing_secret=settings.token_signing_secret,
        privacy_salt=settings.privacy_salt,
    )


def remote_ip_from_request(request: Request) -> str | None:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    if request.client:
        return request.client.host
    return None


def service_error_to_http(error: ServiceError) -> HTTPException:
    code = str(error.details.get("error_code", error.code))
    return HTTPException(
        status_code=error.status_code,
        detail={
            "success": False,
            "error_codes": [code],
        },
    )


@router.get("/widget/config")
async def widget_config(site_key: str, domain: str, action: str) -> dict[str, object]:
    return {
        "site_key": site_key,
        "domain": domain,
        "action": action,
        "challenge_endpoint": "/api/challenge",
        "answer_endpoint": "/api/challenge/{challenge_id}/answer",
        "verify_endpoint": "/api/verify",
        "widget_url": "/widget.js",
    }


@router.post("/challenge", response_model=ChallengeCreateResponse)
async def create_challenge(
    payload: ChallengeCreateRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    token_service: TokenService = Depends(get_token_service),
    rate_limit_backend: RateLimitBackend = Depends(get_rate_limit_backend),
) -> ChallengeCreateResponse:
    service = ChallengeService(
        session=session,
        token_service=token_service,
        rate_limit_backend=rate_limit_backend,
    )
    try:
        response = await service.create_challenge(
            payload,
            remote_ip=remote_ip_from_request(request),
        )
        await session.commit()
        return response
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc


@router.post("/challenge/{challenge_id}/answer", response_model=ChallengeAnswerResponse)
async def answer_challenge(
    challenge_id: UUID,
    payload: ChallengeAnswerRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    token_service: TokenService = Depends(get_token_service),
) -> ChallengeAnswerResponse:
    service = ChallengeService(session=session, token_service=token_service)
    try:
        response = await service.answer_challenge(
            challenge_id,
            payload,
            remote_ip=remote_ip_from_request(request),
        )
        await session.commit()
        return response
    except ServiceError as exc:
        raise service_error_to_http(exc) from exc


@router.post("/verify", response_model=VerifyResponse)
async def verify(
    payload: VerifyRequest,
    session: AsyncSession = Depends(get_session),
    token_service: TokenService = Depends(get_token_service),
    rate_limit_backend: RateLimitBackend = Depends(get_rate_limit_backend),
) -> VerifyResponse:
    service = VerificationService(
        session=session,
        token_service=token_service,
        rate_limit_backend=rate_limit_backend,
    )
    response = await service.verify_token(payload)
    await session.commit()
    return response
