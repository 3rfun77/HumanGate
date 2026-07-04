# Django Example

Run from the repository root after installing example dependencies:

```bash
PYTHONPATH=packages/python-sdk/src:packages/django-plugin/src:examples/django python examples/django/manage.py runserver 9002
```

On Windows PowerShell:

```powershell
$env:PYTHONPATH = "packages/python-sdk/src;packages/django-plugin/src;examples/django"
python examples/django/manage.py runserver 9002
```

Environment variables:

- `HUMANGATE_API_BASE_URL`
- `HUMANGATE_SITE_KEY`
- `HUMANGATE_SECRET_KEY`
- `HUMANGATE_DOMAIN`

This example demonstrates:

- `@captcha_required(action="login")`
- embedded widget HTML
- server-side verification through the Django decorator
