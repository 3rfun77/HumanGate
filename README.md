# HumanGate

HumanGate is a Python-first, self-hosted CAPTCHA platform intended to be a
privacy-friendly alternative to hosted CAPTCHA providers.

The repository is organized as a monorepo:

```text
apps/
  api/          FastAPI public/admin API server
  admin-api/    Optional split admin API service
  worker/       Background jobs and scheduled aggregation
packages/
  python-core/  Framework-neutral CAPTCHA domain logic
  python-sdk/   Generic REST verification client
  django-plugin/
  fastapi-plugin/
  flask-plugin/
  js-widget/
  go-sidecar/   Optional performance sidecar
migrations/     Database migrations
docker/         Local and production deployment files
examples/       Framework integration examples
docs/           Architecture and implementation notes
```

MVP runtime target:

- FastAPI
- PostgreSQL on local dev port `55432`
- Redis on local dev port `56379`
- Procedural CAPTCHA rendering with no external image resources

## Development Setup

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
python -m pip install -r requirements-dev.txt
```

Install example-app dependencies when working with framework examples:

```bash
python -m pip install -r requirements-examples.txt
```

For local configuration, copy `.env.example` to `.env` and replace the token
signing secret and privacy salt before using anything outside development. The
default `admin@localhost` / `humangate-dev-password` account is only for local
bootstrap.

Start local infrastructure, apply migrations, and seed a usable development
project:

```bash
docker compose -f docker/compose.yaml up -d postgres redis
PYTHONPATH=packages/python-core/src:apps/api/src alembic upgrade head
PYTHONPATH=packages/python-core/src:apps/api/src python -m humangate_api.cli seed-dev
```

On Windows PowerShell:

```powershell
docker compose -f docker/compose.yaml up -d postgres redis
$env:PYTHONPATH = "packages/python-core/src;apps/api/src"
alembic upgrade head
python -m humangate_api.cli seed-dev
```

The `seed-dev` command is idempotent. It prints the project `site_key` every
time, and prints the `secret_key` only when it creates a new project.

Run the public challenge/answer/verify smoke test with the seeded keys:

```bash
HUMANGATE_SMOKE_SITE_KEY=site_xxx \
HUMANGATE_SMOKE_SECRET_KEY=secret_xxx \
HUMANGATE_SMOKE_API_BASE_URL=http://127.0.0.1:8000 \
PYTHONPATH=packages/python-core/src:apps/api/src \
python scripts/smoke_public_flow.py
```

Run the admin login/auth smoke test:

```bash
HUMANGATE_SMOKE_API_BASE_URL=http://127.0.0.1:8000 \
PYTHONPATH=packages/python-core/src:apps/api/src \
python scripts/smoke_admin_auth.py
```

Run the API locally from the repository root:

```bash
PYTHONPATH=packages/python-core/src:apps/api/src uvicorn humangate_api.main:app --reload
```

On Windows PowerShell:

```powershell
$env:PYTHONPATH = "packages/python-core/src;apps/api/src"
uvicorn humangate_api.main:app --reload
```

See [docs/project-layers.md](docs/project-layers.md) for the initial layer
boundaries.

See [docs/admin-api.md](docs/admin-api.md) for the current admin API surface.

See [docs/public-api.md](docs/public-api.md) for the current public CAPTCHA
flow.

See [docs/rate-limiting.md](docs/rate-limiting.md) for runtime rate-limit
behavior.

See [docs/sdk-integrations.md](docs/sdk-integrations.md) for Python, FastAPI,
Django, and Flask integration examples.

Example apps:

- `examples/fastapi` on port `9001`
- `examples/django` on port `9002`
- `examples/flask` on port `9003`
