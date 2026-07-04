from enum import Enum


class UserRole(str, Enum):
    owner = "owner"
    admin = "admin"
    developer = "developer"
    viewer = "viewer"


class ProjectStatus(str, Enum):
    active = "active"
    disabled = "disabled"
    deleted = "deleted"


class DomainStatus(str, Enum):
    active = "active"
    disabled = "disabled"


class UnknownActionPolicy(str, Enum):
    strict = "strict"
    auto_create = "auto_create"
    fallback_default = "fallback_default"


class CaptchaType(str, Enum):
    text_image = "text_image"
    math = "math"
    animated_text = "animated_text"
    shaded_text = "shaded_text"
    slider_puzzle = "slider_puzzle"
    rotate_object = "rotate_object"
    drag_shape = "drag_shape"
    follow_path = "follow_path"
    proof_of_work = "proof_of_work"
    honeypot = "honeypot"
    timing = "timing"
    invisible = "invisible"
    audio = "audio"


class Difficulty(str, Enum):
    easy = "easy"
    medium = "medium"
    hard = "hard"
    adaptive = "adaptive"


class ChallengeStatus(str, Enum):
    created = "created"
    solved = "solved"
    failed = "failed"
    expired = "expired"


class RateLimitAlgorithm(str, Enum):
    fixed_window = "fixed_window"
    sliding_window_log = "sliding_window_log"
    sliding_window_counter = "sliding_window_counter"
    token_bucket = "token_bucket"
    leaky_bucket = "leaky_bucket"
    concurrency = "concurrency"
    adaptive_risk = "adaptive_risk"


class RateLimitScope(str, Enum):
    ip = "ip"
    session = "session"
    user = "user"
    email = "email"
    domain = "domain"
    site_key = "site_key"
    action = "action"
    ip_action = "ip_action"
    user_action = "user_action"
    domain_action = "domain_action"
    site_key_action = "site_key_action"


class IPRuleType(str, Enum):
    whitelist = "whitelist"
    blocklist = "blocklist"


class IPRuleMode(str, Enum):
    bypass_captcha = "bypass_captcha"
    bypass_rate_limit = "bypass_rate_limit"
    lower_difficulty = "lower_difficulty"
    force_easy_captcha = "force_easy_captcha"
    force_hard_captcha = "force_hard_captcha"
    block = "block"
    allow_admin_access = "allow_admin_access"


class SafeErrorCode(str, Enum):
    missing_input = "missing_input"
    invalid_secret = "invalid_secret"
    invalid_site_key = "invalid_site_key"
    invalid_domain = "invalid_domain"
    invalid_action = "invalid_action"
    unknown_action = "unknown_action"
    expired_token = "expired_token"
    duplicate_token = "duplicate_token"
    invalid_token = "invalid_token"
    challenge_failed = "challenge_failed"
    rate_limited = "rate_limited"
    blocked_ip = "blocked_ip"
    low_score = "low_score"
    internal_error = "internal_error"
