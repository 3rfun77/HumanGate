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
        def wrapper(*args, **kwargs):
            from flask import abort, current_app, g, request

            configured_fail_open = current_app.config.get("HUMANGATE_FAIL_OPEN", False)
            client = CaptchaClient(
                secret_key=secret_key or current_app.config["HUMANGATE_SECRET_KEY"],
                api_base_url=api_base_url or current_app.config["HUMANGATE_API_BASE_URL"],
                fail_open=configured_fail_open if fail_open is None else fail_open,
            )
            token = request.form.get(token_field) or request.headers.get("X-HumanGate-Token")
            if request.is_json and not token:
                body = request.get_json(silent=True) or {}
                token = body.get(token_field) or body.get("captcha_token") or body.get("humangate_token")
            if not token:
                abort(400, description="CAPTCHA verification failed.")

            domain = expected_domain or current_app.config.get("HUMANGATE_DOMAIN") or request.host.split(":", 1)[0]
            try:
                result = client.verify(
                    response_token=str(token),
                    expected_action=action,
                    domain=domain,
                    remote_ip=_flask_remote_ip(request),
                    session_id=request.cookies.get("humangate_session_id"),
                    user_agent=request.headers.get("user-agent"),
                )
            except HumanGateClientError:
                if configured_fail_open:
                    return view_func(*args, **kwargs)
                abort(502, description="CAPTCHA verification failed.")

            if not result.success:
                abort(400, description="CAPTCHA verification failed.")
            g.humangate = result
            return view_func(*args, **kwargs)

        return wrapper

    return decorator


def _flask_remote_ip(request) -> str | None:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    return request.remote_addr
