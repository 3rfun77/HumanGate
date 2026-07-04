# SDK Integrations

HumanGate framework integrations share the generic Python SDK.

## Python SDK

```python
from humangate import CaptchaClient

client = CaptchaClient(
    secret_key="secret_xxx",
    api_base_url="https://captcha.example.com",
)

result = client.verify(
    response_token=token,
    expected_action="login",
    remote_ip=request_ip,
    domain="example.com",
)
```

`result.success` is the only value applications should trust for allowing the
protected action.

## FastAPI

```python
from fastapi import Depends, FastAPI
from humangate_fastapi import HumanGate

app = FastAPI()
captcha = HumanGate(
    secret_key="secret_xxx",
    api_base_url="https://captcha.example.com",
)


@app.post("/signup")
async def signup(result = Depends(captcha.require(action="signup"))):
    return {"ok": True}
```

The dependency reads the token from:

- `X-HumanGate-Token`
- JSON body field `humangate_token`
- form field `humangate_token`
- query parameter `humangate_token`

## Django

```python
from humangate_django import captcha_required


@captcha_required(action="login")
def login_view(request):
    ...
```

Required settings:

```python
HUMANGATE_SECRET_KEY = "secret_xxx"
HUMANGATE_API_BASE_URL = "https://captcha.example.com"
HUMANGATE_FAIL_OPEN = False
```

## Flask

```python
from humangate_flask import captcha_required


@app.post("/contact")
@captcha_required(action="contact_form")
def contact():
    ...
```

Required config:

```python
app.config["HUMANGATE_SECRET_KEY"] = "secret_xxx"
app.config["HUMANGATE_API_BASE_URL"] = "https://captcha.example.com"
app.config["HUMANGATE_FAIL_OPEN"] = False
```
