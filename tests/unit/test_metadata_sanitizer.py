import pytest

from docs_sync.security.metadata_sanitizer import (
    normalize_dependency,
    sanitize_metadata_text,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("requests>=2.31", "requests>=2.31"),
        ("sample_pkg[extra]==1.2.3", "sample_pkg[extra]==1.2.3"),
        ("direct-package @ https://user:password@example.invalid/pkg", "direct-package"),
        (
            "credentialed @ https://token:private-sentinel@example.invalid/pkg",
            "credentialed",
        ),
        ("--extra-index-url https://user:private-sentinel@example.invalid/simple", None),
        ("https://user:private-sentinel@example.invalid/package.whl", None),
        ("", None),
    ],
)
def test_dependency_normalization_never_retains_arbitrary_urls(raw, expected):
    normalized = normalize_dependency(raw)

    assert normalized == expected
    assert normalized is None or "private-sentinel" not in normalized


@pytest.mark.parametrize(
    "value",
    [
        "password=private-sentinel",
        "https://user:private-sentinel@example.invalid/resource",
        "Bearer private-sentinel",
    ],
)
def test_sensitive_metadata_scalars_are_excluded(value):
    assert sanitize_metadata_text(value) is None


def test_safe_metadata_text_is_preserved():
    assert sanitize_metadata_text("A safe project description.") == (
        "A safe project description."
    )
