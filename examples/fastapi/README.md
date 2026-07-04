# FastAPI Example

Run from the repository root after installing example dependencies:

```bash
PYTHONPATH=packages/python-sdk/src:packages/fastapi-plugin/src uvicorn examples.fastapi.app:app --reload --port 9001
```

On Windows PowerShell:

```powershell
$env:PYTHONPATH = "packages/python-sdk/src;packages/fastapi-plugin/src"
uvicorn examples.fastapi.app:app --reload --port 9001
```

Environment variables:

- `HUMANGATE_API_BASE_URL`
- `HUMANGATE_SITE_KEY`
- `HUMANGATE_SECRET_KEY`
- `HUMANGATE_DOMAIN`

The app demonstrates:

```python
captcha = HumanGate(secret_key="secret_xxx", api_base_url="http://localhost:8000")

@app.post("/signup")
async def signup(result = Depends(captcha.require(action="signup"))):
    ...
```
