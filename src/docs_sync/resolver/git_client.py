"""Read-only Git operations used to create immutable repository snapshots."""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Sequence

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.security.redactor import SecretRedactor


class GitClient:
    """Resolve local refs and export Git snapshots without checking out code."""

    def __init__(self, timeout_seconds: float = 60.0) -> None:
        if timeout_seconds <= 0:
            raise ValueError("Git timeout must be greater than zero.")
        self._timeout_seconds = timeout_seconds

    def local_head(self, repository: Path) -> str | None:
        if not self._has_git_metadata(repository):
            return None
        result = self._run(("rev-parse", "--verify", "HEAD^{commit}"), repository)
        if result.returncode:
            return None
        return result.stdout.strip()

    def repository_root(self, path: Path) -> Path:
        if not self._has_git_metadata(path):
            return path
        result = self._run(("rev-parse", "--show-toplevel"), path)
        if result.returncode:
            return path
        return Path(result.stdout.strip()).resolve()

    @staticmethod
    def _has_git_metadata(path: Path) -> bool:
        candidate = path
        while candidate != candidate.parent:
            if (candidate / ".git").exists():
                return True
            candidate = candidate.parent
        return False

    def resolve_local_reference(
        self, repository: Path, reference_type: str, reference: str
    ) -> str:
        if reference_type == "branch":
            expression = f"refs/heads/{reference}^{{commit}}"
        elif reference_type == "commit":
            if not re.fullmatch(r"[0-9a-fA-F]{7,64}", reference):
                raise SyncError(
                    ErrorCode.REFERENCE_RESOLUTION_FAILED,
                    "Invalid local commit reference.",
                    reference=reference,
                )
            expression = f"{reference}^{{commit}}"
        else:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                "Local repositories support only branch and commit references.",
                reference=reference,
            )

        result = self._run(
            ("rev-parse", "--verify", "--end-of-options", expression),
            repository,
        )
        if result.returncode:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                "Unable to resolve local repository reference.",
                reference=reference,
            )
        return result.stdout.strip()

    def commit_timestamp(self, repository: Path, revision: str) -> datetime:
        result = self._run(
            ("show", "-s", "--format=%cI", revision),
            repository,
        )
        if result.returncode:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                "Unable to read the selected commit timestamp.",
                reference=revision,
            )
        try:
            timestamp = datetime.fromisoformat(result.stdout.strip())
        except ValueError:
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "Git returned an invalid commit timestamp.",
                reference=revision,
            ) from None
        if timestamp.tzinfo is None:
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "Git returned an invalid commit timestamp.",
                reference=revision,
            )
        return timestamp

    def snapshot_local(self, repository: Path, revision: str) -> tempfile.TemporaryDirectory:
        temporary_directory = tempfile.TemporaryDirectory(prefix="docs-sync-")
        snapshot_root = Path(temporary_directory.name) / "snapshot"
        try:
            snapshot_root.mkdir()
            self._export_archive(repository, revision, snapshot_root)
        except OSError as error:
            temporary_directory.cleanup()
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                f"Unable to create local repository snapshot: {reason}",
            ) from None
        except SyncError:
            temporary_directory.cleanup()
            raise
        return temporary_directory

    def snapshot_remote(
        self,
        clone_url: str,
        revision: str,
        token: str | None,
        *,
        workspace: Path | None = None,
    ) -> tempfile.TemporaryDirectory | Path:
        resolved_workspace: Path | None = None
        if workspace is not None:
            resolved_workspace = workspace.expanduser().resolve()
            if resolved_workspace.exists() or resolved_workspace.is_symlink():
                raise SyncError(
                    ErrorCode.INPUT_RESOLUTION_FAILED,
                    "Remote workspace must be a new, non-existing directory.",
                    path=str(resolved_workspace),
                )
            if not resolved_workspace.parent.is_dir():
                raise SyncError(
                    ErrorCode.INPUT_RESOLUTION_FAILED,
                    "Remote workspace parent directory does not exist.",
                    path=str(resolved_workspace.parent),
                )
            temporary_directory = tempfile.TemporaryDirectory(
                prefix=".docs-sync-stage-",
                dir=resolved_workspace.parent,
            )
        else:
            temporary_directory = tempfile.TemporaryDirectory(prefix="docs-sync-")
        base_path = Path(temporary_directory.name)
        git_path = base_path / "repository"
        snapshot_root = base_path / "snapshot"
        try:
            snapshot_root.mkdir()
            self._run(
                ("init", "--quiet", str(git_path)),
                None,
                check=True,
            )
            self._run(
                ("remote", "add", "origin", clone_url),
                git_path,
                check=True,
            )
            self._run(
                ("fetch", "--depth=1", "--quiet", "origin", revision),
                git_path,
                token=token,
                check=True,
            )
            self._export_archive(git_path, revision, snapshot_root)
            if resolved_workspace is not None:
                os.replace(snapshot_root, resolved_workspace)
                temporary_directory.cleanup()
                return resolved_workspace
        except OSError as error:
            temporary_directory.cleanup()
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                f"Unable to create remote repository snapshot: {reason}",
            ) from None
        except SyncError:
            temporary_directory.cleanup()
            raise
        return temporary_directory

    def _export_archive(self, repository: Path, revision: str, destination: Path) -> None:
        redactor = self._redactor()
        command = ["git", "-C", str(repository), "archive", "--format=tar", revision]
        try:
            with tempfile.TemporaryFile() as error_output:
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=error_output,
                    env=self._environment(),
                )
                if process.stdout is None:
                    raise SyncError(
                        ErrorCode.INPUT_RESOLUTION_FAILED,
                        "Unable to read repository snapshot.",
                    )
                try:
                    with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
                        self._extract_archive(archive, destination)
                    return_code = process.wait(timeout=self._timeout_seconds)
                except SyncError:
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                    raise
                except (OSError, tarfile.TarError, subprocess.TimeoutExpired):
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                    raise SyncError(
                        ErrorCode.INPUT_RESOLUTION_FAILED,
                        "Unable to read repository snapshot.",
                        reference=revision,
                    ) from None
                error_output.seek(0)
                detail = error_output.read(8192).decode("utf-8", errors="replace")
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                f"Unable to create repository snapshot: {reason}",
                reference=revision,
            ) from None

        if return_code:
            safe_detail = redactor.redact(detail)
            message = (
                "Unable to create repository snapshot."
                if safe_detail == "Not Found"
                else f"Unable to create repository snapshot: {safe_detail}"
            )
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                message,
                reference=revision,
            )

    @staticmethod
    def _extract_archive(
        archive: tarfile.TarFile,
        destination: Path,
    ) -> None:
        destination_root = destination.resolve()
        for member in archive:
            name = member.name
            relative_path = PurePosixPath(name)
            if (
                not name
                or "\\" in name
                or ":" in name
                or relative_path.is_absolute()
                or not relative_path.parts
                or any(part in ("", ".", "..") for part in relative_path.parts)
                or re.match(r"^[A-Za-z]:", name)
            ):
                raise SyncError(
                    ErrorCode.INPUT_RESOLUTION_FAILED,
                    "Repository archive contains an unsafe path.",
                )

            target = destination.joinpath(*relative_path.parts)
            try:
                target.resolve().relative_to(destination_root)
            except ValueError:
                raise SyncError(
                    ErrorCode.INPUT_RESOLUTION_FAILED,
                    "Repository archive contains an unsafe path.",
                ) from None

            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(member)
                if source is None:
                    raise SyncError(
                        ErrorCode.INPUT_RESOLUTION_FAILED,
                        "Unable to read repository snapshot file.",
                        path=str(target),
                    )
                with source, target.open("xb") as output:
                    shutil.copyfileobj(source, output, length=64 * 1024)
            # Symlinks and special files are intentionally not materialized.

    def _run(
        self,
        arguments: Sequence[str],
        cwd: Path | None,
        *,
        token: str | None = None,
        check: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        command = ["git", *arguments]
        try:
            result = subprocess.run(
                command,
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self._timeout_seconds,
                env=self._environment(token),
                check=False,
            )
        except FileNotFoundError:
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "Git executable was not found.",
            ) from None
        except subprocess.TimeoutExpired:
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "Git operation timed out.",
            ) from None
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                f"Unable to run Git: {reason}",
            ) from None

        if result.returncode and check:
            message = result.stderr.lower()
            if (
                "authentication failed" in message
                or "could not read username" in message
            ):
                raise SyncError(
                    ErrorCode.ACCESS_DENIED,
                    "GitHub denied repository access.",
                )
            safe_detail = self._redactor(token).redact(result.stderr)
            detail = "" if safe_detail == "Not Found" else f" {safe_detail}"
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                f"Git operation failed with exit code {result.returncode}.{detail}",
            )
        return result

    @staticmethod
    def _environment(token: str | None = None) -> dict[str, str]:
        environment = os.environ.copy()
        environment["GIT_TERMINAL_PROMPT"] = "0"
        environment["GIT_CONFIG_NOSYSTEM"] = "1"
        environment["GIT_CONFIG_GLOBAL"] = os.devnull
        if token:
            credential = base64.b64encode(
                f"x-access-token:{token}".encode("utf-8")
            ).decode("ascii")
            environment["GIT_CONFIG_COUNT"] = "1"
            environment["GIT_CONFIG_KEY_0"] = "http.extraheader"
            environment["GIT_CONFIG_VALUE_0"] = f"AUTHORIZATION: basic {credential}"
        return environment

    @staticmethod
    def _redactor(token: str | None = None) -> SecretRedactor:
        if not token:
            return SecretRedactor()
        credential = base64.b64encode(
            f"x-access-token:{token}".encode("utf-8")
        ).decode("ascii")
        return SecretRedactor(
            known_secrets=(token, credential, f"AUTHORIZATION: basic {credential}")
        )
