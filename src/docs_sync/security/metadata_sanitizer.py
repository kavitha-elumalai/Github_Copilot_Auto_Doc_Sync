"""Fail-closed filtering for values copied from project metadata files."""

from __future__ import annotations

import re

from docs_sync.security.redactor import REDACTED, RedactionError, SecretRedactor

_DISTRIBUTION_NAME = r"[A-Za-z0-9][A-Za-z0-9._-]*"
_EXTRAS = r"(?:\[[A-Za-z0-9_,.-]+\])?"
_VERSION = (
    r"(?:===|==|~=|!=|<=|>=|<|>)\s*[A-Za-z0-9][A-Za-z0-9.*+!_-]*"
)
_SAFE_REQUIREMENT = re.compile(
    rf"^\s*(?P<name>{_DISTRIBUTION_NAME}{_EXTRAS})"
    rf"(?P<version>\s*{_VERSION}(?:\s*,\s*{_VERSION})*)?"
    r"(?:\s*;.*)?\s*$"
)
_DIRECT_REQUIREMENT = re.compile(
    rf"^\s*(?P<name>{_DISTRIBUTION_NAME}{_EXTRAS})\s*@\s*\S+",
    re.IGNORECASE,
)


def sanitize_metadata_text(value: object) -> str | None:
    """Return a metadata scalar only when redaction leaves it unchanged."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        sanitized = SecretRedactor().redact(value.strip())
    except RedactionError:
        return None
    if sanitized == "Not Found" or REDACTED in sanitized or sanitized != value.strip():
        return None
    return sanitized


def normalize_dependency(value: object) -> str | None:
    """Keep package names and version constraints; discard arbitrary values."""
    if not isinstance(value, str):
        return None
    requirement = value.strip()
    if not requirement or requirement.startswith(("#", "-", "--")):
        return None

    direct = _DIRECT_REQUIREMENT.match(requirement)
    if direct:
        return direct.group("name")

    match = _SAFE_REQUIREMENT.fullmatch(requirement)
    if not match:
        return None
    normalized = match.group("name")
    version = match.group("version")
    return f"{normalized}{version or ''}".strip()
