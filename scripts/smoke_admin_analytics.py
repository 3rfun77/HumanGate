from __future__ import annotations

import asyncio
import json
import os

import httpx

from humangate_api.main import app

if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


async def main() -> int:
    email = os.getenv("HUMANGATE_ADMIN_EMAIL", "admin@localhost")
    password = os.getenv("HUMANGATE_ADMIN_PASSWORD", "humangate-dev-password")
    api_base_url = os.getenv("HUMANGATE_SMOKE_API_BASE_URL")

    client_kwargs = {"base_url": api_base_url or "http://testserver"}
    if api_base_url is None:
        client_kwargs["transport"] = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(**client_kwargs) as client:
        login_response = await client.post(
            "/admin/auth/login",
            json={"email": email, "password": password},
        )
        login_response.raise_for_status()
        access_token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        projects_response = await client.get("/admin/projects", headers=headers)
        projects_response.raise_for_status()
        projects = projects_response.json()
        if not projects:
            raise RuntimeError("Expected at least one project for analytics smoke test.")

        project_id = projects[0]["id"]
        overview_response = await client.get(
            f"/admin/projects/{project_id}/analytics/overview",
            headers=headers,
        )
        overview_response.raise_for_status()
        overview = overview_response.json()

        actions_response = await client.get(
            f"/admin/projects/{project_id}/analytics/actions",
            headers=headers,
        )
        actions_response.raise_for_status()
        actions = actions_response.json()

        verification_logs_response = await client.get(
            f"/admin/projects/{project_id}/logs/verifications",
            headers=headers,
            params={"limit": 10},
        )
        verification_logs_response.raise_for_status()
        verification_logs = verification_logs_response.json()

        security_logs_response = await client.get(
            f"/admin/projects/{project_id}/logs/security",
            headers=headers,
            params={"limit": 10},
        )
        security_logs_response.raise_for_status()
        security_logs = security_logs_response.json()

        await client.post("/admin/auth/logout", headers=headers)

    print(
        json.dumps(
            {
                "success": True,
                "project_id": project_id,
                "challenges_created": overview["challenges_created"],
                "verifications_success": overview["verifications_success"],
                "verifications_failed": overview["verifications_failed"],
                "action_count": len(actions),
                "verification_log_count": len(verification_logs),
                "security_log_count": len(security_logs),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
