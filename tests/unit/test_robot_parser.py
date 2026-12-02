from pathlib import Path

import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES
from docs_sync.parsers.robot_parser import RobotParser


def test_robot_keywords_test_cases_variables_and_metadata_are_sorted(tmp_path):
    source = tmp_path / "suite.robot"
    source.write_text(
        "*** Settings ***\n"
        "Library    RequestsLibrary\n"
        "Resource   common.resource\n"
        "Metadata   Environment    production\n"
        "Library    SecretPassword=private-value\n"
        "\n"
        "*** Variables ***\n"
        "${BASE_URL}    https://example.invalid\n"
        "${SERVICE_TOKEN}    private-value\n"
        "\n"
        "*** Keywords ***\n"
        "Log In\n"
        "    [Arguments]    ${username}\n"
        "    No Operation\n"
        "Create User\n"
        "\n"
        "*** Test Cases ***\n"
        "Smoke Test\n"
        "    Log In\n"
        "Permission Test\n"
        "\n"
        "# export COMMENTED_MODE=comment-private-value\n"
        "# %{RUNTIME_ENVIRONMENT}\n",
        encoding="utf-8",
    )

    result = RobotParser().parse_file(source)

    assert result.keywords == ("Create User", "Log In")
    assert result.test_cases == ("Permission Test", "Smoke Test")
    assert result.variables == ("BASE_URL", "SERVICE_TOKEN")
    assert result.environment_variables == (
        "COMMENTED_MODE",
        "RUNTIME_ENVIRONMENT",
    )
    assert result.configuration_metadata == (
        "Library: RequestsLibrary",
        "Metadata: Environment production",
        "Resource: common.resource",
    )
    assert "private-value" not in repr(result)


def test_missing_robot_file_returns_empty_result(tmp_path):
    result = RobotParser().parse_file(tmp_path / "missing.resource")

    assert result.keywords == ()
    assert result.test_cases == ()
    assert result.environment_variables == ()


def test_robot_binary_source_is_unsupported(tmp_path):
    source = tmp_path / "binary.robot"
    source.write_bytes(b"\x00\x01private-secret")

    with pytest.raises(SyncError) as error:
        RobotParser().parse_file(source)

    assert error.value.code is ErrorCode.REQUIRED_FILE_UNSUPPORTED
    assert "private-secret" not in str(error.value)
    assert error.value._path == str(source)


def test_robot_invalid_utf8_reports_safe_parse_error(tmp_path):
    source = tmp_path / "invalid.robot"
    source.write_bytes(b"*** Test Cases ***\n\xff")

    with pytest.raises(SyncError) as error:
        RobotParser().parse_file(source)

    assert error.value.code is ErrorCode.PARSING_FAILED
    assert error.value._path == str(source)


def test_robot_source_over_limit_reports_resource_error(tmp_path):
    source = tmp_path / "large.resource"
    with source.open("wb") as file:
        file.truncate(MAX_INPUT_FILE_SIZE_BYTES + 1)

    with pytest.raises(SyncError) as error:
        RobotParser().parse_file(source)

    assert error.value.code is ErrorCode.RESOURCE_LIMIT_EXCEEDED
    assert error.value._path == str(source)


def test_robot_parser_rejects_non_path_input():
    with pytest.raises(TypeError):
        RobotParser().parse_file("suite.robot")
