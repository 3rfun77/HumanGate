export type HumanGateTheme = "light" | "dark" | "auto";

export type HumanGateRenderOptions = {
  siteKey: string;
  action: string;
  apiBaseUrl?: string;
  domain?: string;
  theme?: HumanGateTheme;
  tokenField?: string;
  callback?: (token: string) => void;
};

export type HumanGateChallengeResponse = {
  challenge_id: string;
  challenge_token: string;
  challenge_type: string;
  difficulty: string;
  payload: {
    kind: "math" | "text_image" | string;
    prompt?: string;
    svg?: string;
    input_type?: string;
  };
  expires_in_seconds: number;
};

export type HumanGateAnswerResponse = {
  success: boolean;
  response_token?: string | null;
  error_codes: string[];
  expires_in_seconds?: number | null;
};

type WidgetState = {
  challenge?: HumanGateChallengeResponse;
  hiddenInput: HTMLInputElement;
  input?: HTMLInputElement;
  status: HTMLElement;
};

const DEFAULT_TOKEN_FIELD = "humangate_token";

export function render(target: string | HTMLElement, options: HumanGateRenderOptions): void {
  const element = typeof target === "string" ? document.querySelector<HTMLElement>(target) : target;

  if (!element) {
    throw new Error("HumanGate target element was not found.");
  }

  const resolved = resolveOptions(element, options);
  const state = mountShell(element, resolved);
  loadChallenge(element, resolved, state).catch((error) => {
    setStatus(element, state, "error", errorCode(error));
  });
}

export function scan(root: ParentNode = document): void {
  const widgets = root.querySelectorAll<HTMLElement>(".humangate-widget");
  widgets.forEach((element) => {
    if (element.dataset.humangateMounted === "true") {
      return;
    }
    const siteKey = element.dataset.siteKey;
    const action = element.dataset.action;
    if (!siteKey || !action) {
      return;
    }
    render(element, {
      siteKey,
      action,
      apiBaseUrl: element.dataset.apiBaseUrl,
      theme: asTheme(element.dataset.theme),
      tokenField: element.dataset.tokenField,
      domain: element.dataset.domain,
    });
  });
}

function resolveOptions(
  element: HTMLElement,
  options: HumanGateRenderOptions,
): Required<Omit<HumanGateRenderOptions, "callback">> & Pick<HumanGateRenderOptions, "callback"> {
  return {
    siteKey: options.siteKey,
    action: options.action,
    apiBaseUrl: normalizeBaseUrl(options.apiBaseUrl || inferApiBaseUrl()),
    domain: options.domain || window.location.hostname,
    theme: options.theme || asTheme(element.dataset.theme) || "auto",
    tokenField: options.tokenField || DEFAULT_TOKEN_FIELD,
    callback: options.callback,
  };
}

function mountShell(
  element: HTMLElement,
  options: Required<Omit<HumanGateRenderOptions, "callback">> & Pick<HumanGateRenderOptions, "callback">,
): WidgetState {
  element.dataset.humangateMounted = "true";
  element.dataset.humangateStatus = "loading";
  element.classList.add("humangate-mounted");
  element.innerHTML = "";

  const hiddenInput = document.createElement("input");
  hiddenInput.type = "hidden";
  hiddenInput.name = options.tokenField;
  hiddenInput.autocomplete = "off";

  const media = document.createElement("div");
  media.className = "hg-media";

  const controls = document.createElement("div");
  controls.className = "hg-controls";

  const input = document.createElement("input");
  input.className = "hg-input";
  input.type = "text";
  input.autocomplete = "off";
  input.inputMode = "text";
  input.placeholder = "Answer";

  const submit = document.createElement("button");
  submit.className = "hg-button hg-primary";
  submit.type = "button";
  submit.textContent = "Verify";

  const refresh = document.createElement("button");
  refresh.className = "hg-button";
  refresh.type = "button";
  refresh.textContent = "Refresh";

  const status = document.createElement("div");
  status.className = "hg-status";
  status.setAttribute("aria-live", "polite");

  controls.append(input, submit, refresh);
  element.append(media, controls, status, hiddenInput);

  const state: WidgetState = { hiddenInput, input, status };

  submit.addEventListener("click", () => {
    submitAnswer(element, options, state).catch((error) => {
      setStatus(element, state, "error", errorCode(error));
    });
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      submitAnswer(element, options, state).catch((error) => {
        setStatus(element, state, "error", errorCode(error));
      });
    }
  });
  refresh.addEventListener("click", () => {
    hiddenInput.value = "";
    loadChallenge(element, options, state).catch((error) => {
      setStatus(element, state, "error", errorCode(error));
    });
  });

  return state;
}

async function loadChallenge(
  element: HTMLElement,
  options: Required<Omit<HumanGateRenderOptions, "callback">> & Pick<HumanGateRenderOptions, "callback">,
  state: WidgetState,
): Promise<void> {
  setStatus(element, state, "loading", "Loading");
  const response = await request<HumanGateChallengeResponse>(`${options.apiBaseUrl}/api/challenge`, {
    site_key: options.siteKey,
    action: options.action,
    domain: options.domain,
    session_id: sessionId(),
    browser_metadata: {
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || null,
      language: navigator.language || null,
    },
  });
  state.challenge = response;
  state.hiddenInput.value = "";
  if (state.input) {
    state.input.value = "";
    state.input.disabled = false;
  }
  renderChallenge(element, response);
  setStatus(element, state, "ready", "");
}

async function submitAnswer(
  element: HTMLElement,
  options: Required<Omit<HumanGateRenderOptions, "callback">> & Pick<HumanGateRenderOptions, "callback">,
  state: WidgetState,
): Promise<void> {
  if (!state.challenge || !state.input) {
    return;
  }
  const answer = state.input.value.trim();
  if (!answer) {
    setStatus(element, state, "error", "Answer required");
    return;
  }

  setStatus(element, state, "checking", "Checking");
  const response = await request<HumanGateAnswerResponse>(
    `${options.apiBaseUrl}/api/challenge/${state.challenge.challenge_id}/answer`,
    {
      challenge_token: state.challenge.challenge_token,
      answer,
      domain: options.domain,
      session_id: sessionId(),
    },
  );

  if (!response.success || !response.response_token) {
    state.hiddenInput.value = "";
    setStatus(element, state, "error", response.error_codes[0] || "challenge_failed");
    return;
  }

  state.hiddenInput.value = response.response_token;
  state.input.disabled = true;
  setStatus(element, state, "solved", "Verified");
  options.callback?.(response.response_token);
  element.dispatchEvent(
    new CustomEvent("humangate:verified", {
      bubbles: true,
      detail: { token: response.response_token, action: options.action },
    }),
  );
}

function renderChallenge(element: HTMLElement, challenge: HumanGateChallengeResponse): void {
  const media = element.querySelector<HTMLElement>(".hg-media");
  if (!media) {
    return;
  }
  media.innerHTML = "";
  if (challenge.payload.kind === "text_image" && challenge.payload.svg) {
    media.innerHTML = challenge.payload.svg;
    return;
  }
  const prompt = document.createElement("div");
  prompt.className = "hg-prompt";
  prompt.textContent = challenge.payload.prompt || "Complete the challenge";
  media.append(prompt);
}

async function request<T>(url: string, body: object): Promise<T> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const error = new Error("HumanGate request failed");
    (error as Error & { payload?: unknown }).payload = payload;
    throw error;
  }
  return response.json() as Promise<T>;
}

function setStatus(element: HTMLElement, state: WidgetState, status: string, text: string): void {
  element.dataset.humangateStatus = status;
  state.status.textContent = text;
}

function errorCode(error: unknown): string {
  const payload = (error as { payload?: { detail?: { error_codes?: string[] } } })?.payload;
  const codes = payload?.detail?.error_codes;
  if (Array.isArray(codes) && codes.length > 0) {
    return codes[0];
  }
  return "network_error";
}

function normalizeBaseUrl(value: string): string {
  return value.replace(/\/+$/, "");
}

function inferApiBaseUrl(): string {
  const script = document.currentScript as HTMLScriptElement | null;
  if (script?.src) {
    return new URL(script.src).origin;
  }
  return window.location.origin;
}

function sessionId(): string {
  const key = "humangate_session_id";
  const existing = window.sessionStorage.getItem(key);
  if (existing) {
    return existing;
  }
  const value = "hg_" + randomId();
  window.sessionStorage.setItem(key, value);
  return value;
}

function randomId(): string {
  if ("randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function asTheme(value: string | undefined): HumanGateTheme | undefined {
  if (value === "light" || value === "dark" || value === "auto") {
    return value;
  }
  return undefined;
}

declare global {
  interface Window {
    HumanGate?: {
      render: typeof render;
      scan: typeof scan;
    };
  }
}

window.HumanGate = { render, scan };

class HumanGateCaptchaElement extends HTMLElement {
  connectedCallback(): void {
    if (this.dataset.humangateMounted === "true") {
      return;
    }
    const siteKey = this.getAttribute("site-key");
    const action = this.getAttribute("action");
    if (!siteKey || !action) {
      return;
    }
    render(this, {
      siteKey,
      action,
      apiBaseUrl: this.getAttribute("api-base-url") || undefined,
      theme: asTheme(this.getAttribute("theme") || undefined),
      tokenField: this.getAttribute("token-field") || undefined,
      domain: this.getAttribute("domain") || undefined,
    });
  }
}

if ("customElements" in window && !customElements.get("humangate-captcha")) {
  customElements.define("humangate-captcha", HumanGateCaptchaElement);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => scan());
} else {
  scan();
}
