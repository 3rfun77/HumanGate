# Project Layers

HumanGate starts as a modular monolith with clear package boundaries. The
interfaces should stay stable enough that selected parts can later move to
separate services.

## Runtime Apps

`apps/api` is the main FastAPI service. It owns HTTP routing, request parsing,
authentication for admin APIs, dependency injection, and response formatting.

`apps/admin-api` is reserved for a future split admin service. In the MVP, admin
routes can live in `apps/api` and move later without changing core services.

`apps/worker` owns background jobs: log aggregation, webhook delivery, expired
token cleanup, replay analysis, and suspicious activity summaries.

## Core Package

`packages/python-core` contains framework-neutral logic:

- project, domain, key, action, challenge, token, verification services
- SQLAlchemy models and Pydantic schemas
- procedural CAPTCHA rendering primitives
- rate limit algorithms and storage interfaces
- risk scoring and analytics contracts
- safe error codes and shared enums

The core package must not import FastAPI, Django, Flask, or dashboard code.

## Integration Packages

The framework plugins are thin adapters:

- `packages/django-plugin` provides decorators, form fields, template tags, and
  management commands.
- `packages/fastapi-plugin` provides dependencies, async clients, and optional
  mounted routers.
- `packages/flask-plugin` provides decorators, form helpers, and verification
  clients.
- `packages/python-sdk` provides the generic REST verification client used by
  framework integrations.
- `packages/js-widget` provides the browser widget and web component.

Plugins should use the generic REST verification flow by default. Embedded mode
can reuse `python-core` directly.

## Sidecar

`packages/go-sidecar` is optional. It can later host high-throughput rendering,
token verification, edge-safe config snapshots, and distributed rate limiting.

The sidecar consumes explicit config structs generated from the API server. It
does not own PostgreSQL schema migrations.

## Data Stores

MVP:

- PostgreSQL for projects, domains, actions, keys, challenges, verification
  tokens, audit logs, and configuration.
- Redis for rate limits, replay markers, short-lived challenge state, and locks.

Production:

- PostgreSQL plus Redis.
- Partition high-volume verification logs by time.

Large SaaS:

- PostgreSQL for configuration.
- Redis for hot-path limits and replay detection.
- ClickHouse for high-volume analytics and long-term event queries.

## Dependency Direction

```text
apps/api          -> packages/python-core
apps/worker       -> packages/python-core
framework plugins -> REST API client and optionally python-core
js-widget         -> public API only
go-sidecar        -> generated config/contracts
```

The dependency direction should not be reversed.
