# HumanGate Python SDK

Generic REST client for server-side CAPTCHA verification.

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

if not result.success:
    raise PermissionError(result.error_codes)
```
