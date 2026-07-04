# Backend Architecture

HumanGate is designed as a secure, self-hosted CAPTCHA platform with a
framework-neutral core and a standalone API server.

## Services

- `ProjectService`: create, update, disable, list projects, rotate keys.
- `KeyService`: generate site keys, hash secret keys, verify and revoke keys.
- `DomainService`: validate exact and safe wildcard domains.
- `ActionTemplateService`: manage default action templates.
- `ActionService`: resolve project actions and unknown-action policy.
- `ChallengeService`: select type/difficulty, generate procedural payloads, and
  validate answers.
- `TokenService`: sign, verify, expire, and mark single-use tokens.
- `VerificationService`: perform server-side verification and return safe error
  codes.
- `RateLimitService`: enforce fixed window, sliding window, token bucket, leaky
  bucket, concurrency, and adaptive risk-based limits.
- `IPRuleService`: apply project and action scoped CIDR allow/block behavior.
- `RiskService`: calculate privacy-preserving risk scores from local signals.
- `AnalyticsService`: write event logs and aggregate project/action metrics.
- `AdminService`: expose project, action, key, rules, logs, and dashboard APIs.

## Public API Flow

Challenge creation:

1. Widget sends `site_key`, `domain`, `action`, `session_id`, and browser
   metadata.
2. API resolves the project by site key.
3. Domain and action are validated.
4. IP rules and rate limits are applied.
5. Risk score selects CAPTCHA type and difficulty.
6. Challenge is generated procedurally.
7. A signed short-lived challenge token is returned.

Verification:

1. Website backend sends `secret_key`, `response_token`, `expected_action`,
   `domain`, and `remote_ip`.
2. Secret key is verified server-side.
3. Token signature, expiry, single-use status, site key, domain, and action are
   validated.
4. IP rules, rate limits, and final risk scoring run.
5. Token use and verification attempt are persisted.
6. API returns `success`, `score`, `action`, `domain`, `challenge_type`, and safe
   error codes.

## Secure Defaults

- Secret keys are never exposed to the frontend.
- Tokens are signed, short-lived, single-use, and bound to site key, domain, and
  action.
- IP addresses and user agents should be hashed for persistent logs.
- Unknown actions default to `auto_create` in development and `strict` in
  production.
- Redis is required for production rate limiting and replay markers.
- PostgreSQL is the persistent source of truth.
- Error responses use stable safe codes, not internal exception messages.

## Safe Error Codes

```text
missing_input
invalid_secret
invalid_site_key
invalid_domain
invalid_action
unknown_action
expired_token
duplicate_token
invalid_token
challenge_failed
rate_limited
blocked_ip
low_score
internal_error
```
