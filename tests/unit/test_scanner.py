import os
from pathlib import Path

import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES
from docs_sync.scanner import scan_repository


def test_scanner_includes_supported_metadata_files(tmp_path):
    for filename in (
        "app.py",
        "pyproject.toml",
        "setup.cfg",
        "setup.py",
        "requirements-dev.txt",
        ".env.production",
    ):
        (tmp_path / filename).write_text("# file\n", encoding="utf-8")

    supported, _, _ = scan_repository(tmp_path)

    assert {relative for _, relative in supported} == {
        "app.py",
        "pyproject.toml",
        "setup.cfg",
        "setup.py",
        "requirements-dev.txt",
        ".env.production",
    }


def test_scanner_rejects_oversized_configuration_file(tmp_path):
    config = tmp_path / "pyproject.toml"
    with config.open("wb") as file:
        file.truncate(MAX_INPUT_FILE_SIZE_BYTES + 1)

    with pytest.raises(SyncError) as error:
        scan_repository(tmp_path)

    assert error.value.code is ErrorCode.RESOURCE_LIMIT_EXCEEDED
    assert error.value._path == "pyproject.toml"


def test_scanner_rejects_binary_configuration_file(tmp_path):
    (tmp_path / "pyproject.toml").write_bytes(b"[project]\nname = '\x00'\n")

    with pytest.raises(SyncError) as error:
        scan_repository(tmp_path)

    assert error.value.code is ErrorCode.REQUIRED_FILE_UNSUPPORTED
    assert error.value._path == "pyproject.toml"


def test_scanner_reports_inaccessible_subdirectory(monkeypatch, tmp_path):
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / "app.py").write_text("def example():\n    pass\n", encoding="utf-8")
    (tmp_path / "root.py").write_text("value = 1\n", encoding="utf-8")
    original_scandir = os.scandir

    def fail_blocked(path):
        if Path(path) == blocked:
            raise PermissionError("Access denied")
        return original_scandir(path)

    monkeypatch.setattr("docs_sync.scanner.os.scandir", fail_blocked)

    with pytest.raises(SyncError) as error:
        scan_repository(tmp_path)

    assert error.value.code is ErrorCode.FILE_READ_FAILED
    assert error.value._path == "blocked"
    assert "Unable to scan repository directory" in error.value._message
