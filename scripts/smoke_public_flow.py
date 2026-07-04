from __future__ import annotations

import asyncio
import json
import os
import re
import secrets
from typing import Any

import httpx

from humangate_api.main import app

if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def solve_challenge(payload: dict[str, Any]) -> str:
    kind = payload.get("kind")
    if kind == "math":
        prompt = str(payload["prompt"])
        match = re.search(r"(-?\d+)\s*([+\-*])\s*(-?\d+)", prompt)
        if match is None:
            raise RuntimeError(f"Cannot parse math prompt: {prompt}")
        left = int(match.group(1))
        operator = match.group(2)
        right = int(match.group(3))
        if operator == "+":
            return str(left + right)
        if operator == "-":
            return str(left - right)
        if operator == "*":
            return str(left * right)
        raise RuntimeError(f"Unsupported math operator: {operator}")

    if kind == "text_image":
        svg = str(payload["svg"])
        chars = re.findall(r"<text\b[^>]*>([^<])</text>", svg)
        if not chars:
            raise RuntimeError("Cannot parse text_image SVG payload.")
        return "".join(chars)

    raise RuntimeError(f"Unsupported challenge kind: {kind}")


async def main() -> int:
    site_key = os.environ["HUMANGATE_SMOKE_SITE_KEY"]
    secret_key = os.environ["HUMANGATE_SMOKE_SECRET_KEY"]
    api_base_url = os.getenv("HUMANGATE_SMOKE_API_BASE_URL")
    domain = os.getenv("HUMANGATE_SMOKE_DOMAIN", "example.test")
    action = os.getenv("HUMANGATE_SMOKE_ACTION", "password_reset")
    session_id = os.getenv("HUMANGATE_SMOKE_SESSION", f"smoke-session-{secrets.token_hex(8)}")
    remote_ip = os.getenv(
        "HUMANGATE_SMOKE_REMOTE_IP",
        f"198.51.100.{secrets.randbelow(254) + 1}",
    )

    headers = {"X-Forwarded-For": remote_ip}
    client_kwargs = {"base_url": api_base_url or "http://testserver"}
    if api_base_url is None:
        client_kwargs["transport"] = httpx.ASGITransport(app=app, client=(remote_ip, 50000))

    async with httpx.AsyncClient(**client_kwargs) as client:
        challenge_response = await client.post(
            "/api/challenge",
            headers=headers,
            json={
                "site_key": site_key,
                "domain": domain,
                "action": action,
                "session_id": session_id,
                "browser_metadata": {"smoke": True},
            },
        )
        challenge_response.raise_for_status()
        challenge = challenge_response.json()

        answer = solve_challenge(challenge["payload"])
        answer_response = await client.post(
            f"/api/challenge/{challenge['challenge_id']}/answer",
            headers=headers,
            json={
                "challenge_token": challenge["challenge_token"],
                "answer": answer,
                "domain": domain,
                "session_id": session_id,
            },
        )
        answer_response.raise_for_status()
        answer_result = answer_response.json()
        if not answer_result["success"]:
            raise RuntimeError(f"Challenge answer failed: {answer_result}")

        verify_response = await client.post(
            "/api/verify",
            json={
                "secret_key": secret_key,
                "response_token": answer_result["response_token"],
                "expected_action": action,
                "domain": domain,
                "remote_ip": remote_ip,
                "session_id": session_id,
                "user_agent": "HumanGate smoke test",
            },
        )
        verify_response.raise_for_status()
        verify_result = verify_response.json()
        if not verify_result["success"]:
            raise RuntimeError(f"Verification failed: {verify_result}")

    print(
        json.dumps(
            {
                "success": True,
                "challenge_id": challenge["challenge_id"],
                "challenge_type": challenge["challenge_type"],
                "action": verify_result["action"],
                "domain": verify_result["domain"],
                "score": verify_result["score"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
