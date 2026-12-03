from pathlib import Path

import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES
from docs_sync.parsers.python_parser import PythonParser


def test_public_functions_and_async_functions_are_sorted(tmp_path):
    source = tmp_path / "service.py"
    source.write_text(
        "def public_one():\n"
        "    pass\n"
        "async def public_two():\n"
        "    pass\n"
        "def _private():\n"
        "    pass\n"
        "class Client:\n"
        "    def public_method(self):\n"
        "        pass\n"
        "    def _private_method(self):\n"
        "        pass\n",
        encoding="utf-8",
    )

    result = PythonParser().parse_file(source)

    assert result.functions == ("public_method", "public_one", "public_two")


def test_static_route_decorators_are_collected_and_dynamic_routes_skipped(tmp_path):
    source = tmp_path / "routes.py"
    source.write_text(
        "app = object()\n"
        "router = object()\n"
        "@app.route('/health')\n"
        "def health():\n"
        "    pass\n"
        "@app.route('/items', methods=['POST', 'GET'])\n"
        "def items():\n"
        "    pass\n"
        "@router.delete('/items/<item_id>')\n"
        "def delete_item(item_id):\n"
        "    pass\n"
        "@app.get(dynamic_path)\n"
        "def dynamic():\n"
        "    pass\n",
        encoding="utf-8",
    )

    result = PythonParser().parse_file(source)

    assert result.routes == (
        "DELETE /items/<item_id>",
        "GET /health",
        "GET /items",
        "POST /items",
    )
    assert result.functions == ("delete_item", "dynamic", "health", "items")


def test_missing_python_file_returns_empty_result(tmp_path):
    result = PythonParser().parse_file(tmp_path / "missing.py")

    assert result.functions == ()
    assert result.routes == ()


def test_invalid_python_syntax_reports_safe_file_error(tmp_path):
    source = tmp_path / "invalid.py"
    source.write_text("def broken(:\n", encoding="utf-8")

    with pytest.raises(SyncError) as error:
        PythonParser().parse_file(source)

    assert error.value.code is ErrorCode.PARSING_FAILED
    assert error.value._path == str(source)


def test_binary_python_source_is_unsupported(tmp_path):
    source = tmp_path / "binary.py"
    source.write_bytes(b"\x00\x01private-secret")

    with pytest.raises(SyncError) as error:
        PythonParser().parse_file(source)

    assert error.value.code is ErrorCode.REQUIRED_FILE_UNSUPPORTED
    assert "private-secret" not in str(error.value)
    assert error.value._path == str(source)


def test_python_source_over_limit_reports_resource_error(tmp_path):
    source = tmp_path / "large.py"
    with source.open("wb") as file:
        file.truncate(MAX_INPUT_FILE_SIZE_BYTES + 1)

    with pytest.raises(SyncError) as error:
        PythonParser().parse_file(source)

    assert error.value.code is ErrorCode.RESOURCE_LIMIT_EXCEEDED
    assert error.value._path == str(source)


def test_python_parser_rejects_non_path_input():
    with pytest.raises(TypeError):
        PythonParser().parse_file("service.py")
