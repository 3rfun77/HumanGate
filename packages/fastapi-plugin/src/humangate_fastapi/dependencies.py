from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import HTTPException, Request, status

from humangate import CaptchaClient, CaptchaVerificationResult, HumanGateClientError


class HumanGate:
    def __init__(
        self,
        *,
        secret_key: str,
        api_base_url: str,
        token_field: str = "humangate_token",
        fail_open: bool = False,
        expected_domain: str | None = None,
    ) -> None:
        self.secret_key = secret_key
        self.api_base_url = api_base_url
        self.token_field = token_field
        self.expected_domain = expected_domain
        self.client = CaptchaClient(
            secret_key=secret_key,
            api_base_url=api_base_url,
            fail_open=fail_open,
        )

    def require(
        self,
        *,
        action: str,
        token_field: str | None = None,
        expected_domain: str | None = None,
    ) -> Callable[[Request], Awaitable[CaptchaVerificationResult]]:
        async def dependency(request: Request) -> CaptchaVerificationResult:
            response_token = await self._extract_token(request, token_field or self.token_field)
            if not response_token:
                raise self._captcha_error(["missing_input"], status.HTTP_400_BAD_REQUEST)

            domain = expected_domain or self.expected_domain or request.url.hostname or request.headers.get("host", "")
            domain = domain.split(":", 1)[0]
            try:
                result = await self.client.verify_async(
                    response_token=response_token,
                    expected_action=action,
                    domain=domain,
                    remote_ip=self._remote_ip(request),
                    session_id=request.cookies.get("humangate_session_id"),
                    user_agent=request.headers.get("user-agent"),
                )
            except HumanGateClientError as exc:
                raise self._captcha_error(["internal_error"], status.HTTP_502_BAD_GATEWAY) from exc

            if not result.success:
                raise self._captcha_error(result.error_codes or ["challenge_failed"], status.HTTP_400_BAD_REQUEST)
            return result

        return dependency

    async def _extract_token(self, request: Request, token_field: str) -> str | None:
        header_token = request.headers.get("x-humangate-token")
        if header_token:
            return header_token

        content_type = request.headers.get("content-type", "")
        if "application/json" in content_type:
            try:
                body = await request.json()
            except ValueError:
                return None
            if isinstance(body, dict):
                value = body.get(token_field) or body.get("captcha_token") or body.get("humangate_token")
                return str(value) if value else None

        if "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
            try:
                form = await request.form()
            except Exception:
                return None
            value = form.get(token_field) or form.get("captcha_token") or form.get("humangate_token")
            return str(value) if value else None

        query_token = request.query_params.get(token_field)
        return str(query_token) if query_token else None

    def _remote_ip(self, request: Request) -> str | None:
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",", 1)[0].strip()
        return request.client.host if request.client else None

    def _captcha_error(self, error_codes: list[str], status_code: int) -> HTTPException:
        return HTTPException(
            status_code=status_code,
            detail={
                "success": False,
                "error_codes": error_codes,
            },
        )
