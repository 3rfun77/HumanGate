from __future__ import annotations

from functools import wraps
from typing import Callable

from humangate import CaptchaClient, HumanGateClientError


def captcha_required(
    action: str,
    *,
    token_field: str = "humangate_token",
    secret_key: str | None = None,
    api_base_url: str | None = None,
    expected_domain: str | None = None,
    fail_open: bool | None = None,
) -> Callable:
    def decorator(view_func: Callable) -> Callable:
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            from django.conf import settings
            from django.http import HttpResponseForbidden

            client = CaptchaClient(
                secret_key=secret_key or settings.HUMANGATE_SECRET_KEY,
                api_base_url=api_base_url or settings.HUMANGATE_API_BASE_URL,
                fail_open=settings.HUMANGATE_FAIL_OPEN if fail_open is None else fail_open,
            )
            token = request.POST.get(token_field) or request.headers.get("X-HumanGate-Token")
            if not token:
                return HttpResponseForbidden("CAPTCHA verification failed.")

            domain = expected_domain or getattr(settings, "HUMANGATE_DOMAIN", None) or _django_host(request)
            try:
                result = client.verify(
                    response_token=token,
                    expected_action=action,
                    domain=domain,
                    remote_ip=_django_remote_ip(request),
                    session_id=request.session.session_key if hasattr(request, "session") else None,
                    user_agent=request.META.get("HTTP_USER_AGENT"),
                )
            except HumanGateClientError:
                if getattr(settings, "HUMANGATE_FAIL_OPEN", False):
                    return view_func(request, *args, **kwargs)
                return HttpResponseForbidden("CAPTCHA verification failed.")

            if not result.success:
                return HttpResponseForbidden("CAPTCHA verification failed.")
            request.humangate = result
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def _django_host(request) -> str:
    return request.get_host().split(":", 1)[0]


def _django_remote_ip(request) -> str | None:
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    return request.META.get("REMOTE_ADDR")
