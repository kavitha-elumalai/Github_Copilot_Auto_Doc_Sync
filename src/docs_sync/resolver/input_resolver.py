"""Resolve local paths and GitHub URLs to repository workspaces."""

from __future__ import annotations

import os
import re
import stat
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.models import ReferenceType, RepositoryInput
from docs_sync.resolver.git_client import GitClient
from docs_sync.resolver.github_client import GitHubClient

_URL_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
_GITHUB_COMPONENT = re.compile(r"^[A-Za-z0-9_.-]+$")


@dataclass(slots=True)
class ResolvedRepository:
    """Resolved source root and selected immutable revision, if available."""

    root: Path
    revision: str | None
    source: str
    publication_root: Path | None = None
    revision_timestamp: datetime | None = None
    _temporary_directory: tempfile.TemporaryDirectory | None = field(
        default=None, repr=False, compare=False
    )

    @property
    def is_temporary(self) -> bool:
        return self._temporary_directory is not None

    def close(self) -> None:
        if self._temporary_directory is not None:
            self._temporary_directory.cleanup()
            self._temporary_directory = None

    def __enter__(self) -> ResolvedRepository:
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()


class InputResolver:
    """Resolve the approved input forms without changing the source repository."""

    def __init__(
        self,
        *,
        git_client: GitClient | None = None,
        github_client: GitHubClient | None = None,
        credential_provider: Callable[[], str | None] | None = None,
    ) -> None:
        self._git = git_client or GitClient()
        self._github = github_client
        self._credential_provider = credential_provider or self._environment_token

    def resolve(
        self,
        repository_input: RepositoryInput,
        *,
        workspace: Path | None = None,
    ) -> ResolvedRepository:
        if not isinstance(repository_input, RepositoryInput):
            raise TypeError("InputResolver requires a RepositoryInput.")

        source = repository_input.source.strip()
        if _URL_SCHEME.match(source) or source.startswith("git@"):
            return self._resolve_github(repository_input, source, workspace)
        if workspace is not None:
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "--workspace is only valid for a GitHub repository URL.",
                path=str(workspace),
            )
        return self._resolve_local(repository_input, source)

    def _resolve_local(
        self, repository_input: RepositoryInput, source: str
    ) -> ResolvedRepository:
        try:
            path = Path(source).expanduser().resolve(strict=True)
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                f"Unable to resolve local repository path: {reason}",
                path=source,
            ) from None
        except RuntimeError:
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "Local repository path contains a symlink loop.",
                path=source,
            ) from None
        try:
            path_mode = path.stat().st_mode
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                f"Unable to access local repository path: {reason}",
                path=str(path),
            ) from None
        if not stat.S_ISDIR(path_mode):
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "Local repository path is not a directory.",
                path=str(path),
            )

        repository_root = self._git.repository_root(path)
        if repository_input.reference_type is ReferenceType.WORKING_TREE:
            revision = self._git.local_head(repository_root)
            return ResolvedRepository(
                root=repository_root,
                revision=revision,
                source=source,
                publication_root=repository_root,
            )

        if repository_input.reference_type is ReferenceType.PULL_REQUEST_HEAD:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                "A pull-request head requires a GitHub repository URL.",
                reference=repository_input.reference,
            )

        reference = repository_input.reference
        if reference is None:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                "Repository reference is missing.",
            )
        revision = self._git.resolve_local_reference(
            repository_root,
            repository_input.reference_type.value,
            reference,
        )
        revision_timestamp = self._git.commit_timestamp(repository_root, revision)
        temporary_directory = self._git.snapshot_local(repository_root, revision)
        return ResolvedRepository(
            root=Path(temporary_directory.name) / "snapshot",
            revision=revision,
            source=source,
            publication_root=repository_root,
            revision_timestamp=revision_timestamp,
            _temporary_directory=temporary_directory,
        )

    def _resolve_github(
        self,
        repository_input: RepositoryInput,
        source: str,
        workspace: Path | None,
    ) -> ResolvedRepository:
        owner, repository, clone_url = self._parse_github_url(source)
        if workspace is None:
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "GitHub URL inputs require a new --workspace directory for persistent output.",
            )
        if repository_input.reference_type is ReferenceType.WORKING_TREE:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                "A GitHub repository URL requires a branch, commit, or pull-request-head reference.",
            )

        github = self._github
        token: str | None = None
        if github is None:
            token = self._get_credential()
            github = GitHubClient(token=token)
        else:
            token = github.token_for_git

        reference = repository_input.reference
        resolved_reference = github.resolve_reference(
            owner,
            repository,
            repository_input.reference_type,
            reference,
        )
        snapshot = self._git.snapshot_remote(
            resolved_reference.clone_url,
            resolved_reference.revision,
            token,
            workspace=workspace,
        )
        if isinstance(snapshot, Path):
            return ResolvedRepository(
                root=snapshot,
                revision=resolved_reference.revision,
                source=source,
                publication_root=snapshot,
            )
        return ResolvedRepository(
            root=Path(snapshot.name) / "snapshot",
            revision=resolved_reference.revision,
            source=source,
            _temporary_directory=snapshot,
        )

    @staticmethod
    def _parse_github_url(source: str) -> tuple[str, str, str]:
        try:
            parsed = urlsplit(source)
            if (
                parsed.scheme.lower() != "https"
                or parsed.hostname is None
                or parsed.hostname.lower() != "github.com"
                or parsed.username is not None
                or parsed.password is not None
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError
            parts = [part for part in parsed.path.strip("/").split("/") if part]
            if len(parts) != 2:
                raise ValueError
            owner, repository = parts
            if repository.lower().endswith(".git"):
                repository = repository[:-4]
            if (
                not _GITHUB_COMPONENT.fullmatch(owner)
                or not _GITHUB_COMPONENT.fullmatch(repository)
                or owner in (".", "..")
                or repository in (".", "..")
            ):
                raise ValueError
        except ValueError:
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "Expected an HTTPS GitHub repository URL without embedded credentials.",
            ) from None
        return owner, repository, f"https://github.com/{owner}/{repository}.git"

    def _get_credential(self) -> str | None:
        try:
            token = self._credential_provider()
        except (OSError, ValueError):
            raise SyncError(
                ErrorCode.AUTHENTICATION_FAILED,
                "Unable to retrieve GitHub credentials.",
            ) from None
        if token is None:
            return None
        if not isinstance(token, str) or (
            not token.isascii()
            or any(ord(character) < 32 or ord(character) == 127 for character in token)
        ):
            raise SyncError(
                ErrorCode.AUTHENTICATION_FAILED,
                "GitHub credential provider returned an invalid credential.",
            )
        token = token.strip()
        return token or None

    @staticmethod
    def _environment_token() -> str | None:
        for variable in ("GITHUB_TOKEN", "GH_TOKEN"):
            token = os.environ.get(variable)
            if token and token.strip():
                return token
        return None
