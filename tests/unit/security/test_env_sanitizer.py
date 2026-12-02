from pathlib import Path

import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES
from docs_sync.security.env_sanitizer import EnvironmentVariableSanitizer


def test_env_file_returns_only_sorted_variable_names(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SERVICE_PASSWORD=private-value\n"
        "export API_TOKEN='another-private-value'\n"
        "# export COMMENTED_KEY=comment-private-value\n"
        "SERVICE_PASSWORD=duplicate-value\n",
        encoding="utf-8",
    )

    names = EnvironmentVariableSanitizer().extract_env_file(env_file)

    assert names == ("API_TOKEN", "COMMENTED_KEY", "SERVICE_PASSWORD")
    assert "private-value" not in repr(names)
    assert "another-private-value" not in repr(names)


def test_comment_extraction_finds_assignments_and_environment_lookups():
    comments = (
        "# export COMMENTED_KEY=comment-private-value",
        "# os.getenv('COMMENTED_FEATURE_FLAG')",
        "# os.environ.get(\"SERVICE_PASSWORD\")",
        "# value = os.environ['DATABASE_URL']",
    )

    names = EnvironmentVariableSanitizer().extract_from_comment_lines(comments)

    assert names == (
        "COMMENTED_FEATURE_FLAG",
        "COMMENTED_KEY",
        "DATABASE_URL",
        "SERVICE_PASSWORD",
    )
    assert "comment-private-value" not in repr(names)


def test_python_comment_extraction_ignores_non_comment_strings(tmp_path):
    source = tmp_path / "app.py"
    source.write_text(
        "example = \"os.getenv('NOT_A_COMMENT')\"\n"
        "# os.getenv('COMMENTED_FLAG')\n",
        encoding="utf-8",
    )

    names = EnvironmentVariableSanitizer().extract_python_comments(source)

    assert names == ("COMMENTED_FLAG",)


def test_missing_environment_file_returns_no_names(tmp_path):
    names = EnvironmentVariableSanitizer().extract_env_file(
        tmp_path / "missing.env"
    )

    assert names == ()


@pytest.mark.parametrize("filename", [".env.production", "production.env"])
def test_alternate_environment_filenames_are_supported(tmp_path, filename):
    env_file = tmp_path / filename
    env_file.write_text("DEPLOYMENT_KEY=private-value\n", encoding="utf-8")

    names = EnvironmentVariableSanitizer().extract_env_file(env_file)

    assert names == ("DEPLOYMENT_KEY",)
    assert "private-value" not in repr(names)


def test_robot_comment_extraction_finds_environment_references(tmp_path):
    source = tmp_path / "settings.robot"
    source.write_text(
        "*** Settings ***\n"
        "# %{SERVICE_TOKEN} is required\n"
        "# export ROBOT_MODE=private-value\n",
        encoding="utf-8",
    )

    names = EnvironmentVariableSanitizer().extract_robot_comments(source)

    assert names == ("ROBOT_MODE", "SERVICE_TOKEN")


def test_environment_file_over_the_input_limit_fails_with_path(tmp_path):
    env_file = tmp_path / ".env"
    with env_file.open("wb") as file:
        file.truncate(MAX_INPUT_FILE_SIZE_BYTES + 1)

    with pytest.raises(SyncError) as error:
        EnvironmentVariableSanitizer().extract_env_file(env_file)

    assert error.value.code is ErrorCode.RESOURCE_LIMIT_EXCEEDED
    assert error.value._path == str(env_file)


def test_unreadable_environment_file_has_typed_path_error(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("PASSWORD=do-not-disclose", encoding="utf-8")
    original_open = Path.open

    def deny_read(self, *args, **kwargs):
        if self == env_file:
            raise PermissionError("Permission denied")
        return original_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", deny_read)

    with pytest.raises(SyncError) as error:
        EnvironmentVariableSanitizer().extract_env_file(env_file)

    assert error.value.code is ErrorCode.FILE_READ_FAILED
    assert error.value._path == str(env_file)
    assert "do-not-disclose" not in str(error.value)


def test_invalid_python_comment_syntax_reports_safe_parse_error(tmp_path):
    source = tmp_path / "invalid.py"
    source.write_text("value = '''unterminated\n# TOKEN=private-value\n", encoding="utf-8")

    with pytest.raises(SyncError) as error:
        EnvironmentVariableSanitizer().extract_python_comments(source)

    assert error.value.code is ErrorCode.PARSING_FAILED
    assert "private-value" not in str(error.value)
