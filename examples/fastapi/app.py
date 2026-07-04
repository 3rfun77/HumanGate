from __future__ import annotations

import os

from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse
from humangate_fastapi import HumanGate

HUMANGATE_API_BASE_URL = os.getenv("HUMANGATE_API_BASE_URL", "http://localhost:8000")
HUMANGATE_SITE_KEY = os.getenv("HUMANGATE_SITE_KEY", "site_xxx")
HUMANGATE_SECRET_KEY = os.getenv("HUMANGATE_SECRET_KEY", "secret_xxx")
HUMANGATE_DOMAIN = os.getenv("HUMANGATE_DOMAIN", "localhost")

app = FastAPI(title="HumanGate FastAPI Example")
captcha = HumanGate(
    secret_key=HUMANGATE_SECRET_KEY,
    api_base_url=HUMANGATE_API_BASE_URL,
    expected_domain=HUMANGATE_DOMAIN,
)


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return f"""
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>HumanGate FastAPI Example</title>
    <script src="{HUMANGATE_API_BASE_URL}/widget.js" async defer></script>
    <style>
      body {{
        margin: 0;
        min-height: 100vh;
        display: grid;
        place-items: center;
        font: 15px system-ui, -apple-system, Segoe UI, sans-serif;
        background: #f6f8fb;
        color: #172033;
      }}
      main {{
        width: min(420px, calc(100vw - 32px));
      }}
      form {{
        display: grid;
        gap: 14px;
      }}
      input, button {{
        min-height: 40px;
        border-radius: 6px;
        border: 1px solid #cbd5e1;
        padding: 0 12px;
        font: inherit;
      }}
      button {{
        border-color: #165a72;
        background: #165a72;
        color: white;
        cursor: pointer;
      }}
    </style>
  </head>
  <body>
    <main>
      <h1>Signup</h1>
      <form method="post" action="/signup">
        <input name="email" type="email" placeholder="email@example.com" autocomplete="email" required>
        <div
          class="humangate-widget"
          data-site-key="{HUMANGATE_SITE_KEY}"
          data-action="signup"
          data-domain="{HUMANGATE_DOMAIN}"
          data-token-field="humangate_token">
        </div>
        <button type="submit">Create account</button>
      </form>
    </main>
  </body>
</html>
"""


@app.post("/signup")
async def signup(result=Depends(captcha.require(action="signup"))) -> dict[str, object]:
    return {
        "ok": True,
        "captcha": {
            "score": result.score,
            "action": result.action,
            "challenge_type": result.challenge_type,
        },
    }
