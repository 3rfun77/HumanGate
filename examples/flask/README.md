# Flask Example

Run from the repository root after installing example dependencies:

```bash
PYTHONPATH=packages/python-sdk/src:packages/flask-plugin/src flask --app examples.flask.app run --port 9003
```

On Windows PowerShell:

```powershell
$env:PYTHONPATH = "packages/python-sdk/src;packages/flask-plugin/src"
flask --app examples.flask.app run --port 9003
```

Environment variables:

- `HUMANGATE_API_BASE_URL`
- `HUMANGATE_SITE_KEY`
- `HUMANGATE_SECRET_KEY`
- `HUMANGATE_DOMAIN`

The app demonstrates:

- embedded widget HTML
- `@captcha_required(action="contact_form")`
- server-side verification through the Flask decorator
