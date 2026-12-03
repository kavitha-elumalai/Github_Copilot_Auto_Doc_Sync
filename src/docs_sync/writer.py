"""Safe atomic publication of the generated root documentation file."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from docs_sync.errors import ErrorCode, SyncError


class AtomicDocumentWriter:
    def write(self, repository_root: Path, document: str) -> Path:
        root = repository_root.resolve()
        target = root / "Project_DOCS.md"

        if target.is_symlink():
            raise SyncError(
                ErrorCode.OUTPUT_WRITE_FAILED,
                "Project_DOCS.md is an unsafe symlink.",
                path=str(target),
            )
        try:
            target.resolve().relative_to(root)
        except ValueError:
            raise SyncError(
                ErrorCode.OUTPUT_WRITE_FAILED,
                "Project_DOCS.md resolves outside the repository root.",
                path=str(target),
            ) from None

        temporary_path: Path | None = None
        try:
            descriptor, temporary_name = tempfile.mkstemp(
                dir=root,
                prefix=".Project_DOCS.",
                suffix=".tmp",
            )
            temporary_path = Path(temporary_name)
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
                output.write(document)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary_path, target)
            temporary_path = None
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.OUTPUT_WRITE_FAILED,
                f"Unable to write Project_DOCS.md: {reason}",
                path=str(target),
            ) from None
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass
        return target
