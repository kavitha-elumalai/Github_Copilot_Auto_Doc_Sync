import pytest

from docs_sync.models import NOT_FOUND
from docs_sync.security.redactor import (
    REDACTED,
    RedactionError,
    SecretRedactor,
)


def test_redacts_known_values_and_sensitive_assignments():
    known_secret = "known-sentinel-83c"
    token = "ghp_abcdefghijklmnopqrstuvwxyz0123456789"
    text = (
        f"token={known_secret}; PASSWORD=\"secret with spaces\"; "
        f"Authorization: Bearer {token}"
    )

    result = SecretRedactor((known_secret,)).redact(text)

    assert known_secret not in result
    assert "secret with spaces" not in result
    assert token not in result
    assert REDACTED in result


def test_redacts_url_credentials_and_private_key_blocks():
    text = (
        "fetch https://user:password@example.invalid/repo "
        "-----BEGIN RSA PRIVATE KEY-----key-material"
        "-----END RSA PRIVATE KEY-----"
    )

    result = SecretRedactor().redact(text)

    assert "user:password" not in result
    assert "key-material" not in result
    assert REDACTED in result


def test_redacts_non_github_bearer_tokens_in_authorization_headers():
    token = "opaque-access-token-without-a-provider-prefix"

    result = SecretRedactor().redact(f"Authorization: Bearer {token}")

    assert token not in result
    assert REDACTED in result


def test_redacts_basic_authorization_credentials():
    credentials = "dXNlcjpwYXNzd29yZA=="

    result = SecretRedactor().redact(f"Authorization: Basic {credentials}")

    assert credentials not in result
    assert REDACTED in result


@pytest.mark.parametrize("value", [None, "", " \t\n"])
def test_missing_text_uses_not_found(value):
    assert SecretRedactor().redact(value) == NOT_FOUND


def test_unsupported_value_fails_without_stringifying_it():
    class SecretObject:
        def __str__(self):
            return "must-not-be-disclosed"

    with pytest.raises(RedactionError) as error:
        SecretRedactor().redact(SecretObject())  # type: ignore[arg-type]

    assert "must-not-be-disclosed" not in str(error.value)
