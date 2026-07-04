# Rate Limiting

HumanGate stores rate-limit configuration in PostgreSQL and evaluates runtime
limits through a backend adapter.

## Runtime Backends

Implemented backends:

- `InMemoryRateLimitBackend`: development and tests. Process-local only.
- `RedisRateLimitBackend`: production adapter for redis-py compatible async
  clients. It currently uses basic Redis primitives and can later be replaced
  with Lua for stricter atomic token bucket behavior.

## Supported Algorithms

The in-memory backend supports:

- `fixed_window`
- `sliding_window_counter` as fixed-window behavior
- `sliding_window_log`
- `token_bucket`
- `leaky_bucket` as token-bucket behavior
- `adaptive_risk` as fixed-window behavior for now
- `concurrency` as fixed-window behavior for now

## Runtime Scope Keys

Runtime keys are generated from:

- project ID
- rule ID
- configured scope identity

Supported identities:

- `ip`
- `session`
- `user`
- `email`
- `domain`
- `site_key`
- `action`
- combined forms such as `ip_action`, `domain_action`, and `site_key_action`

If a configured rule requires an identity that is unavailable for a request, the
rule is skipped rather than blocking legitimate traffic on missing data.

## Current Enforcement Points

Rate limits are enforced in:

- challenge creation
- server-side verification

IP rules are evaluated before challenge rate limits. `block` rejects the request;
`bypass_rate_limit` and `bypass_captcha` skip runtime rate-limit consumption for
challenge creation.
