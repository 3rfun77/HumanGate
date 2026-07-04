# HumanGate FastAPI Plugin

Planned FastAPI integration:

```python
captcha = HumanGate(...)

@app.post("/signup")
async def signup(result = Depends(captcha.require(action="signup"))):
    ...
```

The dependency verifies tokens with the standalone HumanGate REST API and
returns a `CaptchaVerificationResult` on success. On failure it raises
`HTTPException` with safe `error_codes`.
