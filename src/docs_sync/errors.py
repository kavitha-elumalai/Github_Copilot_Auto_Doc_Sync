"""Typed workflow errors and safe JSON diagnostic handling."""

from __future__ import annotations

import json
import sys
from enum import Enum
from typing import TextIO

from docs_sync.security.redactor import RedactionError, SecretRedactor


class ErrorCode(str, Enum):
    INPUT_RESOLUTION_FAILED = "INPUT_RESOLUTION_FAILED"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    ACCESS_DENIED = "ACCESS_DENIED"
    REFERENCE_RESOLUTION_FAILED = "REFERENCE_RESOLUTION_FAILED"
    RATE_LIMIT_EXHAUSTED = "RATE_LIMIT_EXHAUSTED"
    FILE_READ_FAILED = "FILE_READ_FAILED"
    REQUIRED_FILE_UNSUPPORTED = "REQUIRED_FILE_UNSUPPORTED"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"
    PARSING_FAILED = "PARSING_FAILED"
    GENERATION_FAILED = "GENERATION_FAILED"
    OUTPUT_WRITE_FAILED = "OUTPUT_WRITE_FAILED"
    LANGUAGE_RESOLUTION_FAILED = "LANGUAGE_RESOLUTION_FAILED"
    REDACTION_FAILED = "REDACTION_FAILED"


REDACTION_FAILURE_MESSAGE = (
    "Diagnostic suppressed because it could not be safely sanitized."
)


class SyncError(Exception):
    """Workflow failure whose raw detail is available only to ErrorHandler."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        path: str | None = None,
        reference: str | None = None,
    ) -> None:
        if not isinstance(code, ErrorCode):
            raise TypeError("SyncError code must be an ErrorCode.")
        if not isinstance(message, str) or not message.strip():
            raise ValueError("SyncError message must be a non-empty string.")
        if path is not None and not isinstance(path, str):
            raise TypeError("SyncError path must be a string or None.")
        if reference is not None and not isinstance(reference, str):
            raise TypeError("SyncError reference must be a string or None.")

        self.code = code
        self._message = message
        self._path = path
        self._reference = reference
        # Exception args and str(error) must not expose raw diagnostic content.
        super().__init__(code.value)


class ErrorHandler:
    """Converts workflow errors into sanitized, stable JSON diagnostics."""

    def __init__(self, redactor: SecretRedactor | None = None) -> None:
        self._redactor = redactor or SecretRedactor()

    def to_payload(self, error: SyncError) -> dict[str, str]:
        if not isinstance(error, SyncError):
            raise TypeError("ErrorHandler accepts SyncError instances only.")

        try:
            payload = {
                "code": error.code.value,
                "message": self._redactor.redact(error._message),
            }
            if error._path:
                payload["path"] = self._redactor.redact(error._path)
            if error._reference:
                payload["reference"] = self._redactor.redact(error._reference)
            return payload
        except RedactionError:
            return {
                "code": ErrorCode.REDACTION_FAILED.value,
                "message": REDACTION_FAILURE_MESSAGE,
            }

    def to_json(self, error: SyncError) -> str:
        return json.dumps(self.to_payload(error), sort_keys=True)

    def write(self, error: SyncError, stream: TextIO | None = None) -> int:
        """Write one diagnostic to stderr (or the supplied stream)."""
        output = stream if stream is not None else sys.stderr
        output.write(self.to_json(error))
        output.write("\n")
        return 2 if error.code is ErrorCode.INPUT_RESOLUTION_FAILED else 1
