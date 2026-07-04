from __future__ import annotations

import os

from flask import Flask, render_template_string
from humangate_flask import captcha_required

HUMANGATE_API_BASE_URL = os.getenv("HUMANGATE_API_BASE_URL", "http://localhost:8000")
HUMANGATE_SITE_KEY = os.getenv("HUMANGATE_SITE_KEY", "site_xxx")
HUMANGATE_SECRET_KEY = os.getenv("HUMANGATE_SECRET_KEY", "secret_xxx")
HUMANGATE_DOMAIN = os.getenv("HUMANGATE_DOMAIN", "localhost")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY", "dev-only-human-gate-example"),
    HUMANGATE_API_BASE_URL=HUMANGATE_API_BASE_URL,
    HUMANGATE_SITE_KEY=HUMANGATE_SITE_KEY,
    HUMANGATE_SECRET_KEY=HUMANGATE_SECRET_KEY,
    HUMANGATE_DOMAIN=HUMANGATE_DOMAIN,
    HUMANGATE_FAIL_OPEN=False,
)


@app.get("/")
def index():
    return render_template_string(
        PAGE,
        api_base_url=HUMANGATE_API_BASE_URL,
        site_key=HUMANGATE_SITE_KEY,
        domain=HUMANGATE_DOMAIN,
    )


@app.post("/contact")
@captcha_required(action="contact_form")
def contact():
    return {"ok": True, "message": "Contact form accepted."}


PAGE = """
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>HumanGate Flask Example</title>
    <script src="{{ api_base_url }}/widget.js" async defer></script>
    <style>
      body {
        margin: 0;
        min-height: 100vh;
        display: grid;
        place-items: center;
        font: 15px system-ui, -apple-system, Segoe UI, sans-serif;
        background: #f6f8fb;
        color: #172033;
      }
      main {
        width: min(420px, calc(100vw - 32px));
      }
      form {
        display: grid;
        gap: 14px;
      }
      input, textarea, button {
        min-height: 40px;
        border-radius: 6px;
        border: 1px solid #cbd5e1;
        padding: 0 12px;
        font: inherit;
      }
      textarea {
        min-height: 96px;
        padding: 10px 12px;
      }
      button {
        border-color: #165a72;
        background: #165a72;
        color: white;
        cursor: pointer;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Contact</h1>
      <form method="post" action="/contact">
        <input name="email" type="email" placeholder="email@example.com" autocomplete="email" required>
        <textarea name="message" placeholder="Message" required></textarea>
        <div
          class="humangate-widget"
          data-site-key="{{ site_key }}"
          data-action="contact_form"
          data-domain="{{ domain }}"
          data-token-field="humangate_token">
        </div>
        <button type="submit">Send</button>
      </form>
    </main>
  </body>
</html>
"""


if __name__ == "__main__":
    app.run(port=9003, debug=True)
