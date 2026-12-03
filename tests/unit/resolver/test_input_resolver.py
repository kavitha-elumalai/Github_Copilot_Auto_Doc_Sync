import base64
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.models import ReferenceType, RepositoryInput
from docs_sync.resolver import git_client as git_client_module
from docs_sync.resolver.git_client import GitClient
from docs_sync.resolver.github_client import GitHubReference
from docs_sync.resolver.input_resolver import InputResolver


def _git(repository: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repository), *arguments],
        capture_output=True,
        check=True,
        text=True,
    )
    return result.stdout.strip()


def _make_repository(path: Path) -> tuple[Path, str]:
    path.mkdir()
    subprocess.run(["git", "init", str(path)], capture_output=True, check=True)
    _git(path, "config", "user.name", "Documentation Sync Tests")
    _git(path, "config", "user.email", "docs-sync-tests@example.invalid")
    (path / "project.py").write_text("value = 'committed'\n", encoding="utf-8")
    _git(path, "add", "project.py")
    _git(path, "commit", "-m", "initial")
    _git(path, "branch", "-M", "main")
    return path, _git(path, "rev-parse", "HEAD")


def test_working_tree_resolution_uses_local_root_without_copying(tmp_path):
    repository, revision = _make_repository(tmp_path / "source")
    (repository / "project.py").write_text("value = 'working tree'\n", encoding="utf-8")

    resolved = InputResolver().resolve(
        RepositoryInput(str(repository), ReferenceType.WORKING_TREE)
    )

    assert resolved.root == repository.resolve()
    assert resolved.revision == revision
    assert not resolved.is_temporary
    assert (resolved.root / "project.py").read_text(encoding="utf-8") == (
        "value = 'working tree'\n"
    )


def test_local_branch_resolution_exports_immutable_snapshot(tmp_path):
    repository, revision = _make_repository(tmp_path / "source")
    (repository / "project.py").write_text("value = 'uncommitted'\n", encoding="utf-8")

    with InputResolver().resolve(
        RepositoryInput(str(repository), ReferenceType.BRANCH, "main")
    ) as resolved:
        assert resolved.is_temporary
        assert resolved.revision == revision
        assert resolved.revision_timestamp == datetime.fromisoformat(
            _git(repository, "show", "-s", "--format=%cI", revision)
        )
        assert (resolved.root / "project.py").read_text(encoding="utf-8") == (
            "value = 'committed'\n"
        )
        assert not (resolved.root / ".git").exists()
        assert _git(repository, "status", "--porcelain") == "M project.py"

    assert not resolved.root.exists()


def test_local_commit_reference_resolves_to_snapshot(tmp_path):
    repository, revision = _make_repository(tmp_path / "source")

    with InputResolver().resolve(
        RepositoryInput(str(repository), ReferenceType.COMMIT, revision)
    ) as resolved:
        assert resolved.revision == revision
        assert (resolved.root / "project.py").is_file()


def test_empty_non_git_working_tree_is_valid_input(tmp_path):
    empty_directory = tmp_path / "empty"
    empty_directory.mkdir()

    resolved = InputResolver().resolve(
        RepositoryInput(str(empty_directory), ReferenceType.WORKING_TREE)
    )

    assert resolved.root == empty_directory.resolve()
    assert resolved.revision is None


def test_invalid_local_reference_reports_reference_error(tmp_path):
    repository, _ = _make_repository(tmp_path / "source")

    with pytest.raises(SyncError) as error:
        InputResolver().resolve(
            RepositoryInput(str(repository), ReferenceType.BRANCH, "missing")
        )

    assert error.value.code is ErrorCode.REFERENCE_RESOLUTION_FAILED
    assert error.value._reference == "missing"


def test_invalid_local_path_reports_input_error(tmp_path):
    with pytest.raises(SyncError) as error:
        InputResolver().resolve(
            RepositoryInput(str(tmp_path / "missing"), ReferenceType.WORKING_TREE)
        )

    assert error.value.code is ErrorCode.INPUT_RESOLUTION_FAILED


def test_local_pull_request_reference_is_rejected(tmp_path):
    repository, _ = _make_repository(tmp_path / "source")

    with pytest.raises(SyncError) as error:
        InputResolver().resolve(
            RepositoryInput(
                str(repository), ReferenceType.PULL_REQUEST_HEAD, "12"
            )
        )

    assert error.value.code is ErrorCode.REFERENCE_RESOLUTION_FAILED


def test_remote_url_with_embedded_credentials_is_rejected():
    with pytest.raises(SyncError) as error:
        InputResolver().resolve(
            RepositoryInput(
                "https://user:private-token@github.com/org/project.git",
                ReferenceType.BRANCH,
                "main",
            )
        )

    assert error.value.code is ErrorCode.INPUT_RESOLUTION_FAILED
    assert "private-token" not in str(error.value)


def test_credential_provider_rejects_header_control_characters():
    token = "private-token\n"
    resolver = InputResolver(credential_provider=lambda: token)

    with pytest.raises(SyncError) as error:
        resolver._get_credential()

    assert error.value.code is ErrorCode.AUTHENTICATION_FAILED
    assert token not in error.value._message


def test_github_resolution_uses_validated_head_origin_and_protected_token(tmp_path):
    class FakeGitHubClient:
        token_for_git = "protected-token"

        def resolve_reference(self, owner, repository, reference_type, reference):
            assert (owner, repository) == ("base-owner", "project")
            assert reference_type is ReferenceType.PULL_REQUEST_HEAD
            assert reference == "42"
            return GitHubReference(
                "a" * 40,
                "https://github.com/fork-owner/project-fork.git",
            )

    class FakeGitClient:
        def snapshot_remote(self, clone_url, revision, token, *, workspace=None):
            assert clone_url == "https://github.com/fork-owner/project-fork.git"
            assert revision == "a" * 40
            assert token == "protected-token"
            assert workspace == tmp_path / "remote-workspace"
            workspace.mkdir()
            return workspace

    with InputResolver(
        git_client=FakeGitClient(),
        github_client=FakeGitHubClient(),
    ).resolve(
        RepositoryInput(
            "https://github.com/base-owner/project",
            ReferenceType.PULL_REQUEST_HEAD,
            "42",
        ),
        workspace=tmp_path / "remote-workspace",
    ) as resolved:
        assert resolved.revision == "a" * 40
        assert resolved.root.is_dir()
        assert resolved.publication_root == resolved.root


def test_github_resolution_requires_persistent_workspace():
    with pytest.raises(SyncError) as error:
        InputResolver().resolve(
            RepositoryInput(
                "https://github.com/org/project",
                ReferenceType.BRANCH,
                "main",
            )
        )

    assert error.value.code is ErrorCode.INPUT_RESOLUTION_FAILED
    assert "--workspace" in error.value._message


def test_git_remote_snapshot_fetches_sha_without_checkout(tmp_path):
    source, revision = _make_repository(tmp_path / "source")

    temporary_directory = GitClient().snapshot_remote(
        str(source), revision, token=None
    )
    snapshot = Path(temporary_directory.name) / "snapshot"
    try:
        assert (snapshot / "project.py").read_text(encoding="utf-8") == (
            "value = 'committed'\n"
        )
        assert not (snapshot / ".git").exists()
        assert _git(source, "status", "--porcelain") == ""
    finally:
        temporary_directory.cleanup()


def test_git_remote_snapshot_persists_to_explicit_workspace(tmp_path):
    source, revision = _make_repository(tmp_path / "source")
    workspace = tmp_path / "persistent-checkout"

    result = GitClient().snapshot_remote(
        str(source),
        revision,
        token=None,
        workspace=workspace,
    )

    assert result == workspace
    assert (workspace / "project.py").read_text(encoding="utf-8") == (
        "value = 'committed'\n"
    )
    assert not (workspace / ".git").exists()
    assert _git(source, "status", "--porcelain") == ""


def test_git_remote_snapshot_refuses_existing_workspace(tmp_path):
    workspace = tmp_path / "existing-workspace"
    workspace.mkdir()
    existing_file = workspace / "keep.txt"
    existing_file.write_text("unchanged", encoding="utf-8")

    with pytest.raises(SyncError) as error:
        GitClient().snapshot_remote(
            "https://github.com/org/project.git",
            "a" * 40,
            token=None,
            workspace=workspace,
        )

    assert error.value.code is ErrorCode.INPUT_RESOLUTION_FAILED
    assert existing_file.read_text(encoding="utf-8") == "unchanged"


def test_git_errors_redact_tokens_and_encoded_credentials(monkeypatch):
    token = "private-token-value"
    encoded_credential = base64.b64encode(
        f"x-access-token:{token}".encode("utf-8")
    ).decode("ascii")
    stderr = f"remote rejected token={token} credential={encoded_credential}"

    def failed_git(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 1, "", stderr)

    monkeypatch.setattr(git_client_module.subprocess, "run", failed_git)

    with pytest.raises(SyncError) as error:
        GitClient()._run(("fetch",), None, token=token, check=True)

    assert token not in error.value._message
    assert encoded_credential not in error.value._message
