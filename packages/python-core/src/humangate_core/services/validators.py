from __future__ import annotations

import ipaddress
import re

ACTION_NAME_RE = re.compile(r"^[a-z][a-z0-9_.]{1,63}$")


def normalize_action_name(action: str) -> str:
    value = action.strip()
    if not ACTION_NAME_RE.fullmatch(value):
        raise ValueError("Action must match ^[a-z][a-z0-9_.]{1,63}$.")
    return value


def normalize_domain(domain: str) -> tuple[str, bool]:
    value = domain.strip().lower().rstrip(".")
    if not value:
        raise ValueError("Domain is required.")
    if len(value) > 253:
        raise ValueError("Domain must be 253 characters or fewer.")
    if "://" in value or "/" in value:
        raise ValueError("Domain must not include a scheme or path.")
    if value.startswith("*."):
        suffix = value[2:]
        if not suffix or "*" in suffix:
            raise ValueError("Wildcard domains must be in the form *.example.com.")
        _validate_domain_labels(suffix)
        return value, True
    if "*" in value:
        raise ValueError("Wildcard domains must be in the form *.example.com.")
    _validate_domain_labels(value)
    return value, False


def validate_cidr(cidr: str) -> str:
    value = cidr.strip()
    ipaddress.ip_network(value, strict=False)
    return value


def domain_matches_rule(hostname: str, rule_domain: str, is_wildcard: bool) -> bool:
    domain, _ = normalize_domain(hostname)
    rule, _ = normalize_domain(rule_domain)
    if not is_wildcard:
        return domain == rule
    suffix = rule[2:] if rule.startswith("*.") else rule
    return domain.endswith(f".{suffix}") and domain != suffix


def _validate_domain_labels(domain: str) -> None:
    labels = domain.split(".")
    if len(labels) < 2:
        raise ValueError("Domain must include a public suffix, such as example.com.")
    for label in labels:
        if not label:
            raise ValueError("Domain labels must not be empty.")
        if len(label) > 63:
            raise ValueError("Domain labels must be 63 characters or fewer.")
        if label.startswith("-") or label.endswith("-"):
            raise ValueError("Domain labels must not start or end with hyphen.")
        if not re.fullmatch(r"[a-z0-9-]+", label):
            raise ValueError("Domain labels may contain lowercase letters, numbers, and hyphens.")
