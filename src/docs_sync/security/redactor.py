"""Fail-closed sanitization for diagnostics and other free-form text."""

from __future__ import annotations

import re

from docs_sync.models import NOT_FOUND

REDACTED = "[REDACTED]"

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [^-]*PRIVATE KEY-----.*?-----END [^-]*PRIVATE KEY-----",
    re.DOTALL,
)
_SENSITIVE_ASSIGNMENT = re.compile(
    r"""(?im)
    (?P<prefix>\b(?:password|passwd|passphrase|secret|token|authorization|
    credential|api[_-]?key|access[_-]?key|private[_-]?key|client[_-]?secret)
    \b\s*[:=]\s*)
    (?P<value>"[^"\r\n]*"|'[^'\r\n]*'|[^\s,;]+)
    """,
    re.VERBOSE,
)
_AUTH_HEADER = re.compile(
    r"(?im)(?P<prefix>\b(?:authorization|proxy-authorization)\b\s*[:=]\s*)"
    r"(?P<scheme>Bearer|Basic)\s+[^\r\n,;]+"
)
_BEARER_TOKEN = re.compile(
    r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+=*"
)
_GITHUB_TOKEN = re.compile(
    r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"
)
_URL_CREDENTIALS = re.compile(
    r"(?i)(?P<prefix>\b[a-z][a-z0-9+.-]*://)[^/@\s]+@"
)


class RedactionError(ValueError):
    """Raised when a value cannot be safely processed for disclosure."""


class SecretRedactor:
    """Redact known values and common credential formats from text.

    Missing text is represented as ``Not Found``. Unsupported input or a
    sanitization failure raises ``RedactionError``; callers must not fall back
    to the original value.
    """

    __slots__ = ("_known_secrets",)

    def __init__(self, known_secrets: tuple[str, ...] = ()) -> None:
        if type(known_secrets) is not tuple:
            raise RedactionError("Known secrets must be a tuple of strings.")
        if any(type(secret) is not str for secret in known_secrets):
            raise RedactionError("Known secrets must contain only strings.")
        self._known_secrets = tuple(
            sorted(
                (secret for secret in known_secrets if secret),
                key=len,
                reverse=True,
            )
        )

    def redact(self, value: str | None) -> str:
        """Return sanitized text, or fail without returning the input."""
        if value is None:
            return NOT_FOUND
        if type(value) is not str:
            raise RedactionError("Only text values can be safely sanitized.")
        if not value.strip():
            return NOT_FOUND

        try:
            redacted = value
            for secret in self._known_secrets:
                redacted = redacted.replace(secret, REDACTED)
            redacted = _PRIVATE_KEY.sub(REDACTED, redacted)
            redacted = _AUTH_HEADER.sub(
                lambda match: (
                    f"{match.group('prefix')}{match.group('scheme')} {REDACTED}"
                ),
                redacted,
            )
            redacted = _BEARER_TOKEN.sub(f"Bearer {REDACTED}", redacted)
            redacted = _SENSITIVE_ASSIGNMENT.sub(
                lambda match: f"{match.group('prefix')}{REDACTED}", redacted
            )
            redacted = _GITHUB_TOKEN.sub(REDACTED, redacted)
            redacted = _URL_CREDENTIALS.sub(
                lambda match: f"{match.group('prefix')}{REDACTED}@", redacted
            )
            return redacted
        except re.error:
            raise RedactionError(
                "Text could not be safely sanitized."
            ) from None
