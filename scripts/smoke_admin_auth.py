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
        missing_auth_response = await client.get("/admin/projects")
        if missing_auth_response.status_code != 401:
            raise RuntimeError(
                f"Expected /admin/projects without auth to return 401, "
                f"got {missing_auth_response.status_code}: {missing_auth_response.text}"
            )

        login_response = await client.post(
            "/admin/auth/login",
            json={"email": email, "password": password},
        )
        login_response.raise_for_status()
        login = login_response.json()
        access_token = login["access_token"]
        session_id = login["session_id"]
        if not session_id:
            raise RuntimeError("Login response did not include a session_id.")

        projects_response = await client.get(
            "/admin/projects",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        projects_response.raise_for_status()
        projects = projects_response.json()

        sessions_response = await client.get(
            "/admin/auth/sessions",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        sessions_response.raise_for_status()
        sessions = sessions_response.json()
        if session_id not in {item["id"] for item in sessions}:
            raise RuntimeError("Active admin session was not returned by /admin/auth/sessions.")

        users_response = await client.get(
            "/admin/users",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        users_response.raise_for_status()
        users = users_response.json()

        logout_response = await client.post(
            "/admin/auth/logout",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        logout_response.raise_for_status()

        revoked_response = await client.get(
            "/admin/projects",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if revoked_response.status_code != 401:
            raise RuntimeError(
                f"Expected revoked token to return 401, "
                f"got {revoked_response.status_code}: {revoked_response.text}"
            )

    print(
        json.dumps(
            {
                "success": True,
                "session_id": session_id,
                "token_type": login["token_type"],
                "expires_in_seconds": login["expires_in_seconds"],
                "user_email": login["user"]["email"],
                "admin_session_count": len(sessions),
                "admin_user_count": len(users),
                "project_count": len(projects),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
