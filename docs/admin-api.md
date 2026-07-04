# Admin API

The MVP admin API lives under `/admin` in `apps/api`.

Authentication uses short-lived bearer tokens backed by persisted admin
sessions. First login with an active admin user:

```http
POST /admin/auth/login
Content-Type: application/json

{
  "email": "admin@localhost",
  "password": "humangate-dev-password"
}
```

Then pass the returned token on admin requests:

```http
Authorization: Bearer admin_access_token
```

The login response includes `session_id`. Tokens are still short-lived, but the
server can now revoke the backing session immediately on logout, account
deactivation, or explicit session revocation.

The bootstrap `seed-dev` command creates the local `admin@localhost` owner
account when it does not already exist. Read endpoints require any active admin
user. Write endpoints require `owner`, `admin`, or `developer`; system template
seeding and user management require `owner` or `admin`. Project-scoped endpoints
also check project ownership, except global `admin` users can access all
projects.

Implemented backend surfaces:

- `POST /admin/auth/login`
- `POST /admin/auth/logout`
- `GET /admin/auth/sessions`
- `POST /admin/auth/sessions/{session_id}/revoke`
- `GET /admin/users`
- `POST /admin/users`
- `GET /admin/users/{user_id}`
- `PATCH /admin/users/{user_id}`
- `DELETE /admin/users/{user_id}`
- `GET /admin/projects`
- `POST /admin/projects`
- `GET /admin/projects/{project_id}`
- `PATCH /admin/projects/{project_id}`
- `DELETE /admin/projects/{project_id}`
- `POST /admin/projects/{project_id}/keys/rotate`
- `GET /admin/projects/{project_id}/domains`
- `POST /admin/projects/{project_id}/domains`
- `DELETE /admin/domains/{domain_id}`
- `GET /admin/action-templates`
- `POST /admin/action-templates/seed`
- `GET /admin/projects/{project_id}/actions`
- `POST /admin/projects/{project_id}/actions`
- `GET /admin/actions/{action_id}`
- `PATCH /admin/actions/{action_id}`
- `DELETE /admin/actions/{action_id}`
- `GET /admin/actions/{action_id}/rate-limits`
- `POST /admin/actions/{action_id}/rate-limits`
- `PATCH /admin/rate-limits/{rule_id}`
- `DELETE /admin/rate-limits/{rule_id}`
- `GET /admin/projects/{project_id}/ip-rules`
- `POST /admin/projects/{project_id}/ip-rules`
- `PATCH /admin/ip-rules/{rule_id}`
- `DELETE /admin/ip-rules/{rule_id}`
- `GET /admin/projects/{project_id}/analytics/overview`
- `GET /admin/projects/{project_id}/analytics/actions`
- `GET /admin/projects/{project_id}/logs/verifications`
- `GET /admin/projects/{project_id}/logs/security`

`DELETE /admin/users/{user_id}` is a soft delete for the MVP: it deactivates the
admin user and revokes their active sessions. Users cannot disable their own
account through the API.

Analytics and log endpoints accept optional `period_start` and `period_end`
query parameters as ISO datetimes. When omitted, they use the last 7 days.
Verification and security logs also support `action_id`, `limit`, and `offset`;
`limit` is capped at 500. Log responses expose only hashed IP and user-agent
values.
