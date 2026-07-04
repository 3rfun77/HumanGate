# Database Migrations

Alembic migrations for the HumanGate PostgreSQL schema.

Run from the repository root:

```bash
alembic upgrade head
```

The database URL is read from `HUMANGATE_DATABASE_URL` when set. Otherwise
Alembic uses the local development URL in `alembic.ini`.

The initial migration creates:

- users
- projects
- domains
- action_templates
- project_actions
- rate_limit_rules
- ip_rules
- challenges
- verification_tokens
- verification_attempts
- themes
- webhooks
- admin_audit_logs

It also seeds the system action templates used by project action creation.
