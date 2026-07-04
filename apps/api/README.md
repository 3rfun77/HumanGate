# HumanGate API

FastAPI application for public widget APIs, verification APIs, and MVP admin
APIs.

The API app is intentionally thin:

- Parse HTTP requests.
- Authenticate admin users.
- Call `humangate_core` services.
- Return public contracts and safe errors.

## Bootstrap Commands

After applying migrations, seed built-in action templates:

```bash
PYTHONPATH=packages/python-core/src:apps/api/src python -m humangate_api.cli seed-templates
```

Seed a complete local development project:

```bash
PYTHONPATH=packages/python-core/src:apps/api/src python -m humangate_api.cli seed-dev
```

Useful options:

- `--domain example.test` can be repeated.
- `--action vendor_apply:signup` creates a custom action from a template.
- `--unknown-action-policy strict` overrides the development default.

`seed-dev` is idempotent. It only prints a `secret_key` when it creates a new
project because stored secret keys are hashed.
By default it creates `example.test` and `app.example.test` domains.
