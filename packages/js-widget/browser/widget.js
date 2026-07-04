(function () {
  "use strict";

  var DEFAULT_TOKEN_FIELD = "humangate_token";
  var styleInjected = false;

  function render(target, options) {
    var element = typeof target === "string" ? document.querySelector(target) : target;
    if (!element) {
      throw new Error("HumanGate target element was not found.");
    }
    var resolved = resolveOptions(element, options || {});
    var state = mountShell(element, resolved);
    loadChallenge(element, resolved, state).catch(function (error) {
      setStatus(element, state, "error", errorCode(error));
    });
  }

  function scan(root) {
    var scope = root || document;
    var widgets = scope.querySelectorAll(".humangate-widget");
    widgets.forEach(function (element) {
      if (element.dataset.humangateMounted === "true") {
        return;
      }
      var siteKey = element.dataset.siteKey;
      var action = element.dataset.action;
      if (!siteKey || !action) {
        return;
      }
      render(element, {
        siteKey: siteKey,
        action: action,
        apiBaseUrl: element.dataset.apiBaseUrl,
        theme: asTheme(element.dataset.theme),
        tokenField: element.dataset.tokenField,
        domain: element.dataset.domain
      });
    });
  }

  function resolveOptions(element, options) {
    return {
      siteKey: options.siteKey,
      action: options.action,
      apiBaseUrl: normalizeBaseUrl(options.apiBaseUrl || inferApiBaseUrl()),
      domain: options.domain || window.location.hostname,
      theme: options.theme || asTheme(element.dataset.theme) || "auto",
      tokenField: options.tokenField || DEFAULT_TOKEN_FIELD,
      callback: options.callback
    };
  }

  function mountShell(element, options) {
    injectStyles();
    element.dataset.humangateMounted = "true";
    element.dataset.humangateStatus = "loading";
    element.dataset.humangateTheme = options.theme;
    element.classList.add("humangate-mounted");
    element.innerHTML = "";

    var hiddenInput = document.createElement("input");
    hiddenInput.type = "hidden";
    hiddenInput.name = options.tokenField;
    hiddenInput.autocomplete = "off";

    var media = document.createElement("div");
    media.className = "hg-media";

    var controls = document.createElement("div");
    controls.className = "hg-controls";

    var input = document.createElement("input");
    input.className = "hg-input";
    input.type = "text";
    input.autocomplete = "off";
    input.inputMode = "text";
    input.placeholder = "Answer";
    input.setAttribute("aria-label", "CAPTCHA answer");

    var submit = document.createElement("button");
    submit.className = "hg-button hg-primary";
    submit.type = "button";
    submit.textContent = "Verify";

    var refresh = document.createElement("button");
    refresh.className = "hg-button";
    refresh.type = "button";
    refresh.textContent = "Refresh";

    var status = document.createElement("div");
    status.className = "hg-status";
    status.setAttribute("aria-live", "polite");

    controls.append(input, submit, refresh);
    element.append(media, controls, status, hiddenInput);

    var state = { hiddenInput: hiddenInput, input: input, status: status };
    submit.addEventListener("click", function () {
      submitAnswer(element, options, state).catch(function (error) {
        setStatus(element, state, "error", errorCode(error));
      });
    });
    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        event.preventDefault();
        submitAnswer(element, options, state).catch(function (error) {
          setStatus(element, state, "error", errorCode(error));
        });
      }
    });
    refresh.addEventListener("click", function () {
      hiddenInput.value = "";
      loadChallenge(element, options, state).catch(function (error) {
        setStatus(element, state, "error", errorCode(error));
      });
    });
    return state;
  }

  async function loadChallenge(element, options, state) {
    setStatus(element, state, "loading", "Loading");
    var response = await request(options.apiBaseUrl + "/api/challenge", {
      site_key: options.siteKey,
      action: options.action,
      domain: options.domain,
      session_id: sessionId(),
      browser_metadata: {
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || null,
        language: navigator.language || null
      }
    });
    state.challenge = response;
    state.hiddenInput.value = "";
    state.input.value = "";
    state.input.disabled = false;
    renderChallenge(element, response);
    setStatus(element, state, "ready", "");
  }

  async function submitAnswer(element, options, state) {
    if (!state.challenge) {
      return;
    }
    var answer = state.input.value.trim();
    if (!answer) {
      setStatus(element, state, "error", "Answer required");
      return;
    }
    setStatus(element, state, "checking", "Checking");
    var response = await request(
      options.apiBaseUrl + "/api/challenge/" + state.challenge.challenge_id + "/answer",
      {
        challenge_token: state.challenge.challenge_token,
        answer: answer,
        domain: options.domain,
        session_id: sessionId()
      }
    );
    if (!response.success || !response.response_token) {
      state.hiddenInput.value = "";
      setStatus(element, state, "error", response.error_codes[0] || "challenge_failed");
      return;
    }
    state.hiddenInput.value = response.response_token;
    state.input.disabled = true;
    setStatus(element, state, "solved", "Verified");
    if (typeof options.callback === "function") {
      options.callback(response.response_token);
    }
    element.dispatchEvent(new CustomEvent("humangate:verified", {
      bubbles: true,
      detail: { token: response.response_token, action: options.action }
    }));
  }

  function renderChallenge(element, challenge) {
    var media = element.querySelector(".hg-media");
    if (!media) {
      return;
    }
    media.innerHTML = "";
    if (challenge.payload.kind === "text_image" && challenge.payload.svg) {
      media.innerHTML = challenge.payload.svg;
      return;
    }
    var prompt = document.createElement("div");
    prompt.className = "hg-prompt";
    prompt.textContent = challenge.payload.prompt || "Complete the challenge";
    media.append(prompt);
  }

  async function request(url, body) {
    var response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(body)
    });
    var payload = await response.json().catch(function () {
      return {};
    });
    if (!response.ok) {
      var error = new Error("HumanGate request failed");
      error.payload = payload;
      throw error;
    }
    return payload;
  }

  function setStatus(element, state, status, text) {
    element.dataset.humangateStatus = status;
    state.status.textContent = text;
  }

  function errorCode(error) {
    var detail = error && error.payload && error.payload.detail;
    if (detail && Array.isArray(detail.error_codes) && detail.error_codes.length) {
      return detail.error_codes[0];
    }
    return "network_error";
  }

  function normalizeBaseUrl(value) {
    return String(value || "").replace(/\/+$/, "");
  }

  function inferApiBaseUrl() {
    var script = document.currentScript;
    if (script && script.src) {
      return new URL(script.src).origin;
    }
    return window.location.origin;
  }

  function sessionId() {
    var key = "humangate_session_id";
    var existing = window.sessionStorage.getItem(key);
    if (existing) {
      return existing;
    }
    var value = "hg_" + randomId();
    window.sessionStorage.setItem(key, value);
    return value;
  }

  function randomId() {
    if (crypto.randomUUID) {
      return crypto.randomUUID();
    }
    var bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    return Array.prototype.map.call(bytes, function (byte) {
      return byte.toString(16).padStart(2, "0");
    }).join("");
  }

  function asTheme(value) {
    if (value === "light" || value === "dark" || value === "auto") {
      return value;
    }
    return undefined;
  }

  function injectStyles() {
    if (styleInjected) {
      return;
    }
    styleInjected = true;
    var style = document.createElement("style");
    style.textContent = [
      ".humangate-mounted{box-sizing:border-box;width:100%;max-width:360px;border:1px solid #cbd5e1;border-radius:8px;padding:12px;background:#fff;color:#172033;font:14px/1.4 system-ui,-apple-system,Segoe UI,sans-serif}",
      ".humangate-mounted *{box-sizing:border-box}",
      ".humangate-mounted[data-humangate-theme=dark]{background:#111827;color:#f8fafc;border-color:#334155}",
      ".hg-media{min-height:86px;display:flex;align-items:center;justify-content:center;margin-bottom:10px;overflow:hidden}",
      ".hg-media svg{max-width:100%;height:auto;display:block}",
      ".hg-prompt{width:100%;min-height:64px;display:flex;align-items:center;justify-content:center;border:1px solid #e2e8f0;border-radius:6px;background:#f8fafc;font-size:22px;font-weight:700;letter-spacing:0}",
      ".humangate-mounted[data-humangate-theme=dark] .hg-prompt{background:#1f2937;border-color:#334155}",
      ".hg-controls{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:8px;align-items:center}",
      ".hg-input{min-width:0;height:36px;border:1px solid #cbd5e1;border-radius:6px;padding:0 10px;background:#fff;color:#172033;font:inherit}",
      ".humangate-mounted[data-humangate-theme=dark] .hg-input{background:#0f172a;color:#f8fafc;border-color:#475569}",
      ".hg-button{height:36px;border:1px solid #cbd5e1;border-radius:6px;padding:0 10px;background:#f8fafc;color:#172033;font:inherit;cursor:pointer;white-space:nowrap}",
      ".hg-button:hover{background:#eef2f7}",
      ".hg-primary{background:#165a72;border-color:#165a72;color:#fff}",
      ".hg-primary:hover{background:#10495d}",
      ".hg-status{min-height:20px;margin-top:8px;color:#64748b;font-size:13px}",
      ".humangate-mounted[data-humangate-status=error] .hg-status{color:#b42318}",
      ".humangate-mounted[data-humangate-status=solved] .hg-status{color:#1f7a4d}",
      "@media (prefers-color-scheme:dark){.humangate-mounted[data-humangate-theme=auto]{background:#111827;color:#f8fafc;border-color:#334155}.humangate-mounted[data-humangate-theme=auto] .hg-prompt{background:#1f2937;border-color:#334155}.humangate-mounted[data-humangate-theme=auto] .hg-input{background:#0f172a;color:#f8fafc;border-color:#475569}}"
    ].join("");
    document.head.append(style);
  }

  class HumanGateCaptchaElement extends HTMLElement {
    connectedCallback() {
      if (this.dataset.humangateMounted === "true") {
        return;
      }
      var siteKey = this.getAttribute("site-key");
      var action = this.getAttribute("action");
      if (!siteKey || !action) {
        return;
      }
      render(this, {
        siteKey: siteKey,
        action: action,
        apiBaseUrl: this.getAttribute("api-base-url") || undefined,
        theme: asTheme(this.getAttribute("theme") || undefined),
        tokenField: this.getAttribute("token-field") || undefined,
        domain: this.getAttribute("domain") || undefined
      });
    }
  }

  if ("customElements" in window && !customElements.get("humangate-captcha")) {
    customElements.define("humangate-captcha", HumanGateCaptchaElement);
  }

  window.HumanGate = { render: render, scan: scan };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      scan();
    });
  } else {
    scan();
  }
})();
