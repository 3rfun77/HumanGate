from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass
class CaptchaVerificationResult:
    success: bool
    score: float = 0.0
    action: str | None = None
    domain: str | None = None
    challenge_type: str | None = None
    error_codes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class HumanGateClientError(Exception):
    pass


class CaptchaClient:
    def __init__(
        self,
        *,
        secret_key: str,
        api_base_url: str,
        timeout_seconds: float = 5.0,
        fail_open: bool = False,
    ) -> None:
        self.secret_key = secret_key
        self.api_base_url = api_base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.fail_open = fail_open

    def verify(
        self,
        *,
        response_token: str,
        expected_action: str,
        domain: str,
        remote_ip: str | None = None,
        session_id: str | None = None,
        user_agent: str | None = None,
    ) -> CaptchaVerificationResult:
        payload = {
            "secret_key": self.secret_key,
            "response_token": response_token,
            "expected_action": expected_action,
            "domain": domain,
            "remote_ip": remote_ip,
            "session_id": session_id,
            "user_agent": user_agent,
        }
        try:
            data = self._post_json("/api/verify", payload)
        except HumanGateClientError:
            if self.fail_open:
                return CaptchaVerificationResult(
                    success=True,
                    score=0.0,
                    action=expected_action,
                    domain=domain,
                    metadata={"fail_open": True},
                )
            raise
        return CaptchaVerificationResult(
            success=bool(data.get("success")),
            score=float(data.get("score") or 0.0),
            action=data.get("action"),
            domain=data.get("domain"),
            challenge_type=data.get("challenge_type"),
            error_codes=list(data.get("error_codes") or []),
            metadata=dict(data.get("metadata") or {}),
        )

    async def verify_async(
        self,
        *,
        response_token: str,
        expected_action: str,
        domain: str,
        remote_ip: str | None = None,
        session_id: str | None = None,
        user_agent: str | None = None,
    ) -> CaptchaVerificationResult:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.verify(
                response_token=response_token,
                expected_action=expected_action,
                domain=domain,
                remote_ip=remote_ip,
                session_id=session_id,
                user_agent=user_agent,
            ),
        )

    def _post_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = Request(
            f"{self.api_base_url}{path}",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "humangate-python/0.1.0",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                return self._decode_response(response.read())
        except HTTPError as exc:
            payload = self._decode_response(exc.read())
            detail = payload.get("detail") if isinstance(payload, dict) else None
            raise HumanGateClientError(f"HumanGate verification failed: {detail or exc.code}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise HumanGateClientError(f"HumanGate verification request failed: {exc}") from exc

    def _decode_response(self, raw: bytes) -> dict[str, Any]:
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HumanGateClientError("HumanGate returned invalid JSON.") from exc
        if not isinstance(payload, dict):
            raise HumanGateClientError("HumanGate returned an invalid response shape.")
        return payload
