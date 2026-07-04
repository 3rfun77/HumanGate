from __future__ import annotations

from typing import Any

DEFAULT_ACTION_TEMPLATES: list[dict[str, Any]] = [
    {
        "name": "login",
        "display_name": "Login",
        "category": "authentication",
        "description": "Protects normal user sign-in flows.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "math",
            "difficulty": "medium",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.55,
            "rate_limits": [
                {
                    "name": "login_ip_failed_10m",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 5,
                    "window_seconds": 600,
                },
                {
                    "name": "login_user_hour",
                    "scope": "user_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 10,
                    "window_seconds": 3600,
                },
                {
                    "name": "login_domain_hour",
                    "scope": "domain_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 100,
                    "window_seconds": 3600,
                },
            ],
        },
        "is_system": True,
    },
    {
        "name": "signup",
        "display_name": "Signup",
        "category": "registration",
        "description": "Protects account creation and trial signup flows.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "proof_of_work",
            "difficulty": "medium",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.6,
            "rate_limits": [
                {
                    "name": "signup_ip_minute",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 3,
                    "window_seconds": 60,
                },
                {
                    "name": "signup_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 20,
                    "window_seconds": 3600,
                },
                {
                    "name": "signup_domain_day",
                    "scope": "domain_action",
                    "algorithm": "fixed_window",
                    "limit": 1000,
                    "window_seconds": 86400,
                },
            ],
        },
        "is_system": True,
    },
    {
        "name": "password_reset",
        "display_name": "Password Reset",
        "category": "authentication",
        "description": "Protects password reset request forms.",
        "default_config_json": {
            "captcha_type": "math",
            "fallback_captcha_type": "text_image",
            "difficulty": "medium",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.55,
            "rate_limits": [
                {
                    "name": "password_reset_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 3,
                    "window_seconds": 3600,
                },
                {
                    "name": "password_reset_email_hour",
                    "scope": "email",
                    "algorithm": "sliding_window_counter",
                    "limit": 3,
                    "window_seconds": 3600,
                },
            ],
        },
        "is_system": True,
    },
    {
        "name": "contact_form",
        "display_name": "Contact Form",
        "category": "form",
        "description": "Protects public contact and lead forms.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "math",
            "difficulty": "easy",
            "token_ttl_seconds": 180,
            "risk_threshold": 0.45,
            "rate_limits": [
                {
                    "name": "contact_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 5,
                    "window_seconds": 3600,
                },
                {
                    "name": "contact_session_day",
                    "scope": "session",
                    "algorithm": "fixed_window",
                    "limit": 20,
                    "window_seconds": 86400,
                },
            ],
        },
        "is_system": True,
    },
    {
        "name": "comment_create",
        "display_name": "Comment Create",
        "category": "content",
        "description": "Protects public comment submission flows.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "math",
            "difficulty": "medium",
            "token_ttl_seconds": 180,
            "risk_threshold": 0.5,
            "rate_limits": [
                {
                    "name": "comment_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 10,
                    "window_seconds": 3600,
                }
            ],
        },
        "is_system": True,
    },
    {
        "name": "newsletter_subscribe",
        "display_name": "Newsletter Subscribe",
        "category": "form",
        "description": "Protects lightweight subscription forms.",
        "default_config_json": {
            "captcha_type": "honeypot",
            "fallback_captcha_type": "math",
            "difficulty": "easy",
            "token_ttl_seconds": 180,
            "risk_threshold": 0.4,
            "rate_limits": [
                {
                    "name": "newsletter_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 10,
                    "window_seconds": 3600,
                }
            ],
        },
        "is_system": True,
    },
    {
        "name": "checkout",
        "display_name": "Checkout",
        "category": "commerce",
        "description": "Protects checkout and purchase confirmation flows.",
        "default_config_json": {
            "captcha_type": "invisible",
            "fallback_captcha_type": "text_image",
            "difficulty": "adaptive",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.7,
            "rate_limits": [
                {
                    "name": "checkout_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "token_bucket",
                    "limit": 30,
                    "window_seconds": 3600,
                    "burst_size": 5,
                }
            ],
        },
        "is_system": True,
    },
    {
        "name": "admin_login",
        "display_name": "Admin Login",
        "category": "authentication",
        "description": "Protects privileged admin authentication.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "proof_of_work",
            "difficulty": "hard",
            "token_ttl_seconds": 90,
            "risk_threshold": 0.75,
            "rate_limits": [
                {
                    "name": "admin_login_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 5,
                    "window_seconds": 3600,
                }
            ],
        },
        "is_system": True,
    },
    {
        "name": "api_request",
        "display_name": "API Request",
        "category": "api",
        "description": "Protects unauthenticated or abuse-prone API requests.",
        "default_config_json": {
            "captcha_type": "proof_of_work",
            "fallback_captcha_type": "invisible",
            "difficulty": "adaptive",
            "token_ttl_seconds": 60,
            "risk_threshold": 0.65,
            "rate_limits": [
                {
                    "name": "api_site_key_minute",
                    "scope": "site_key_action",
                    "algorithm": "token_bucket",
                    "limit": 120,
                    "window_seconds": 60,
                    "burst_size": 30,
                }
            ],
        },
        "is_system": True,
    },
    {
        "name": "default_form",
        "display_name": "Default Form",
        "category": "form",
        "description": "Safe default for custom form actions.",
        "default_config_json": {
            "captcha_type": "text_image",
            "fallback_captcha_type": "math",
            "difficulty": "medium",
            "token_ttl_seconds": 120,
            "risk_threshold": 0.5,
            "rate_limits": [
                {
                    "name": "default_form_ip_hour",
                    "scope": "ip_action",
                    "algorithm": "sliding_window_counter",
                    "limit": 10,
                    "window_seconds": 3600,
                }
            ],
        },
        "is_system": True,
    },
]
