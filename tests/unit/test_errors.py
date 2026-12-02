import io
import json

from docs_sync.errors import ErrorCode, ErrorHandler, SyncError
from docs_sync.security.redactor import (
    RedactionError,
    SecretRedactor,
)


def test_error_handler_redacts_messages_and_context():
    secret = "sentinel-diagnostic-secret-94b1"
    error = SyncError(
        ErrorCode.FILE_READ_FAILED,
        f"Unable to read token={secret}",
        path=f"C:/repo/{secret}.py",
        reference=f"branch-{secret}",
    )
    handler = ErrorHandler(SecretRedactor((secret,)))

    payload = handler.to_payload(error)
    encoded = json.dumps(payload)

    assert payload["code"] == ErrorCode.FILE_READ_FAILED.value
    assert secret not in encoded
    assert payload["path"].endswith(".py")
    assert payload["reference"].startswith("branch-")


def test_sync_error_string_does_not_expose_raw_detail():
    error = SyncError(
        ErrorCode.PARSING_FAILED,
        "parser failed with raw-private-value",
    )

    assert str(error) == ErrorCode.PARSING_FAILED.value
    assert "raw-private-value" not in repr(error.args)


def test_error_handler_writes_json_and_returns_input_error_exit_code():
    error = SyncError(
        ErrorCode.INPUT_RESOLUTION_FAILED,
        "No repository content was found.",
    )
    output = io.StringIO()

    exit_code = ErrorHandler().write(error, output)

    assert exit_code == 2
    assert json.loads(output.getvalue()) == {
        "code": "INPUT_RESOLUTION_FAILED",
        "message": "No repository content was found.",
    }


def test_error_handler_suppresses_details_when_redaction_fails():
    class FailingRedactor(SecretRedactor):
        def redact(self, value):
            raise RedactionError("unsafe failure detail")

    error = SyncError(
        ErrorCode.FILE_READ_FAILED,
        "raw sentinel must not escape",
        path="C:/private/path",
    )

    payload = ErrorHandler(FailingRedactor()).to_payload(error)

    assert payload == {
        "code": ErrorCode.REDACTION_FAILED.value,
        "message": "Diagnostic suppressed because it could not be safely sanitized.",
    }
