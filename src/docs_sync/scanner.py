"""Bounded repository traversal for supported source files."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES

_SUPPORTED_SUFFIXES = {
    ".py",
    ".robot",
    ".resource",
}
_ENV_FILENAMES = {".env"}
_SUPPORTED_NAMES = {"setup.py"}


def is_supported_file(path: Path) -> bool:
    name = path.name.lower()
    return (
        path.suffix.lower() in _SUPPORTED_SUFFIXES
        or name in _SUPPORTED_NAMES
        or name in {"pyproject.toml", "setup.cfg"}
        or (name.startswith("requirements") and name.endswith(".txt"))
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


def scan_repository(
    root: Path,
) -> tuple[tuple[Path, str], tuple[Path, str], tuple[str, ...]]:
    root = root.resolve()
    try:
        root_mode = root.stat().st_mode
    except OSError as error:
        reason = error.strerror or "I/O error"
        raise SyncError(
            ErrorCode.INPUT_RESOLUTION_FAILED,
            f"Unable to access repository directory: {reason}",
            path=str(root),
        ) from None
    if not stat.S_ISDIR(root_mode):
        raise SyncError(
            ErrorCode.INPUT_RESOLUTION_FAILED,
            "Repository workspace is not a directory.",
            path=str(root),
        )

    supported: list[tuple[Path, str]] = []
    unsupported: list[tuple[Path, str]] = []
    directory_paths: set[str] = set()
    regular_file_count = 0

    directories = [root]
    while directories:
        directory = directories.pop()
        relative_directory = directory.relative_to(root)
        try:
            with os.scandir(directory) as iterator:
                children = sorted(iterator, key=lambda entry: entry.name.casefold())
        except OSError as error:
            reason = error.strerror or "I/O error"
            display_path = relative_directory.as_posix() or "."
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                f"Unable to scan repository directory: {reason}",
                path=display_path,
            ) from None

        for entry in children:
            path = Path(entry.path)
            relative = path.relative_to(root)
            if any(
                part.casefold() in {".git", "__pycache__"}
                for part in relative.parts
            ):
                continue
            if path.name.casefold() == "project_docs.md":
                continue
            try:
                if entry.is_symlink():
                    continue
                mode = entry.stat(follow_symlinks=False).st_mode
            except OSError as error:
                reason = error.strerror or "I/O error"
                raise SyncError(
                    ErrorCode.FILE_READ_FAILED,
                    f"Unable to inspect repository entry: {reason}",
                    path=relative.as_posix(),
                ) from None

            if stat.S_ISDIR(mode):
                directory_paths.add(relative.as_posix())
                directories.append(path)
                continue
            if not stat.S_ISREG(mode):
                continue
            regular_file_count += 1
            if is_supported_file(path):
                if entry.stat(follow_symlinks=False).st_size > MAX_INPUT_FILE_SIZE_BYTES:
                    raise SyncError(
                        ErrorCode.RESOURCE_LIMIT_EXCEEDED,
                        "Supported file exceeds the 16 MiB input limit.",
                        path=relative.as_posix(),
                    )
                if is_binary_file(path):
                    raise SyncError(
                        ErrorCode.REQUIRED_FILE_UNSUPPORTED,
                        "Supported file is binary or unsupported.",
                        path=relative.as_posix(),
                    )
                supported.append((path, relative.as_posix()))
            else:
                unsupported.append((path, relative.as_posix()))

    if regular_file_count == 0:
        raise SyncError(
            ErrorCode.INPUT_RESOLUTION_FAILED,
            "No repository content was found.",
        )

    supported.sort(key=lambda item: item[1].casefold())
    unsupported.sort(key=lambda item: item[1].casefold())
    return tuple(supported), tuple(unsupported), tuple(sorted(directory_paths))
