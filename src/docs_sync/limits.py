"""Shared resource limits for repository inputs."""

from pathlib import Path

from docs_sync.errors import ErrorCode, SyncError

MAX_INPUT_FILE_SIZE_BYTES = 16 * 1024 * 1024


def read_text_limited(path: Path) -> str:
    """Read one UTF-8 file without exceeding the repository input budget."""
    try:
        with path.open("rb") as source:
            content = source.read(MAX_INPUT_FILE_SIZE_BYTES + 1)
    except OSError as error:
        reason = error.strerror or "I/O error"
        raise SyncError(
            ErrorCode.FILE_READ_FAILED,
            f"Unable to read input file: {reason}",
            path=str(path),
        ) from None

    if len(content) > MAX_INPUT_FILE_SIZE_BYTES:
        raise SyncError(
            ErrorCode.RESOURCE_LIMIT_EXCEEDED,
            "Input file exceeds the 16 MiB limit.",
            path=str(path),
        )
    if b"\x00" in content:
        raise SyncError(
            ErrorCode.REQUIRED_FILE_UNSUPPORTED,
            "Input file is binary or contains unsupported null bytes.",
            path=str(path),
        )
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        raise SyncError(
            ErrorCode.PARSING_FAILED,
            "Input file is not valid UTF-8.",
            path=str(path),
        ) from None
