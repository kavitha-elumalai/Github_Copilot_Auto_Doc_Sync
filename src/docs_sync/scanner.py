"""Bounded repository traversal for supported source files."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES

_SUPPORTED_SUFFIXES = {".py", ".robot", ".resource"}
_ENV_FILENAMES = {".env"}


def is_supported_file(path: Path) -> bool:
    name = path.name.lower()
    return (
        path.suffix.lower() in _SUPPORTED_SUFFIXES
        or name in _ENV_FILENAMES
        or name.startswith(".env.")
        or name.endswith(".env")
    )


def is_binary_file(path: Path) -> bool:
    try:
        with path.open("rb") as source:
            probe = source.read(8192)
    except OSError as error:
        reason = error.strerror or "I/O error"
        raise SyncError(
            ErrorCode.FILE_READ_FAILED,
            f"Unable to inspect file: {reason}",
            path=str(path),
        ) from None
    return b"\x00" in probe


def scan_repository(root: Path) -> tuple[tuple[Path, str], tuple[Path, str], tuple[str, ...]]:
    root = root.resolve()
    if not root.is_dir():
        raise SyncError(
            ErrorCode.INPUT_RESOLUTION_FAILED,
            "Repository workspace is not a directory.",
            path=str(root),
        )

    supported: list[tuple[Path, str]] = []
    unsupported: list[tuple[Path, str]] = []
    directory_paths: set[str] = set()
    regular_file_count = 0

    try:
        entries = sorted(root.rglob("*"), key=lambda item: item.as_posix().lower())
    except OSError as error:
        reason = error.strerror or "I/O error"
        raise SyncError(
            ErrorCode.INPUT_RESOLUTION_FAILED,
            f"Unable to scan repository directory: {reason}",
            path=str(root),
        ) from None

    for path in entries:
        try:
            relative = path.relative_to(root)
        except ValueError:
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "Repository scanner detected a path outside the workspace.",
                path=str(path),
            ) from None
        if any(part == ".git" or part == "__pycache__" for part in relative.parts):
            continue
        if path.name == "PROJECT_DOCS.md":
            continue
        if path.is_symlink():
            continue
        try:
            mode = path.stat().st_mode
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                f"Unable to inspect repository entry: {reason}",
                path=str(relative),
            ) from None

        if stat.S_ISDIR(mode):
            directory_paths.add(relative.as_posix())
            continue
        if not stat.S_ISREG(mode):
            continue
        regular_file_count += 1
        if is_supported_file(path):
            try:
                size = path.stat().st_size
            except OSError as error:
                reason = error.strerror or "I/O error"
                raise SyncError(
                    ErrorCode.FILE_READ_FAILED,
                    f"Unable to inspect file: {reason}",
                    path=str(relative),
                ) from None
            if size > MAX_INPUT_FILE_SIZE_BYTES:
                raise SyncError(
                    ErrorCode.RESOURCE_LIMIT_EXCEEDED,
                    "Supported file exceeds the 16 MiB input limit.",
                    path=str(relative),
                )
            if is_binary_file(path):
                raise SyncError(
                    ErrorCode.REQUIRED_FILE_UNSUPPORTED,
                    "Supported file is binary or unsupported.",
                    path=str(relative),
                )
            supported.append((path, relative.as_posix()))
        else:
            unsupported.append((path, relative.as_posix()))

    if regular_file_count == 0:
        raise SyncError(
            ErrorCode.INPUT_RESOLUTION_FAILED,
            "No repository content was found.",
        )

    return tuple(supported), tuple(unsupported), tuple(sorted(directory_paths))
