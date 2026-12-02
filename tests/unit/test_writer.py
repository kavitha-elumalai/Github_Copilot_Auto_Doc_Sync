from pathlib import Path

import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.writer import AtomicDocumentWriter


def test_writer_overwrites_document_without_changing_sources(tmp_path):
    source = tmp_path / "app.py"
    source.write_text("value = 1\n", encoding="utf-8")

    target = AtomicDocumentWriter().write(tmp_path, "# Documentation\n")

    assert target == tmp_path / "PROJECT_DOCS.md"
    assert target.read_text(encoding="utf-8") == "# Documentation\n"
    assert source.read_text(encoding="utf-8") == "value = 1\n"


def test_writer_preserves_previous_document_after_replacement_failure(monkeypatch, tmp_path):
    target = tmp_path / "PROJECT_DOCS.md"
    target.write_text("old document\n", encoding="utf-8")

    def fail_replace(source, destination):
        raise PermissionError("protected")

    monkeypatch.setattr("docs_sync.writer.os.replace", fail_replace)

    with pytest.raises(SyncError) as error:
        AtomicDocumentWriter().write(tmp_path, "new document\n")

    assert error.value.code is ErrorCode.OUTPUT_WRITE_FAILED
    assert target.read_text(encoding="utf-8") == "old document\n"
    assert not list(tmp_path.glob(".PROJECT_DOCS.*.tmp"))


def test_writer_rejects_document_symlink(monkeypatch, tmp_path):
    outside = tmp_path.parent / "outside-document.md"
    outside.write_text("outside\n", encoding="utf-8")
    target = tmp_path / "PROJECT_DOCS.md"
    original_is_symlink = Path.is_symlink

    def is_document_symlink(path):
        if path == target:
            return True
        return original_is_symlink(path)

    monkeypatch.setattr(Path, "is_symlink", is_document_symlink)

    with pytest.raises(SyncError) as error:
        AtomicDocumentWriter().write(tmp_path, "new document\n")

    assert error.value.code is ErrorCode.OUTPUT_WRITE_FAILED
    assert outside.read_text(encoding="utf-8") == "outside\n"
