import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.models import ReferenceType, RepositoryInput
from docs_sync.resolver.github_client import GitHubReference
from docs_sync.resolver.input_resolver import InputResolver
from docs_sync.workflow import DocumentationWorkflow


def test_workflow_sanitizes_dependencies_and_reports_present_config_files(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        "# export PYPROJECT_KEY=comment-secret\n"
        "[project]\n"
        'name = "sample-project"\n'
        'version = "1.2.3"\n'
        'description = "A safe project."\n'
        'dependencies = ["requests>=2.31", '
        '"internal @ https://user:private-sentinel@example.invalid/pkg"]\n',
        encoding="utf-8",
    )
    (tmp_path / "setup.cfg").write_text(
        "; export SETUP_CFG_KEY=config-comment-secret\n"
        "[metadata]\n"
        "name = fallback-name\n"
        "version = 1.0\n"
        "description = fallback description\n"
        "[options]\n"
        "install_requires =\n"
        "    config-lib==3.0\n",
        encoding="utf-8",
    )
    (tmp_path / "requirements-dev.txt").write_text(
        "# export REQUIREMENTS_KEY=requirements-comment-secret\n"
        "test-lib>=4.0\n"
        "private-lib @ https://token:private-sentinel@example.invalid/pkg\n"
        "--extra-index-url https://user:private-sentinel@example.invalid/simple\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.py").write_text(
        "# export SETUP_PY_KEY=setup-py-comment-secret\n"
        "from setuptools import setup\n"
        "setup(name='fallback-setup-name', install_requires=['setup-lib==5.0'])\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text("def run():\n    pass\n", encoding="utf-8")

    output = DocumentationWorkflow().generate(
        RepositoryInput(str(tmp_path), ReferenceType.WORKING_TREE),
        language="en",
    )
    document = output.read_text(encoding="utf-8")

    assert "- Project name: sample\\-project" in document
    assert "- Version: 1\\.2\\.3" in document
    assert "- Description: A safe project\\." in document
    assert "requests\\>=2\\.31" in document
    assert "config\\-lib==3\\.0" in document
    assert "test\\-lib\\>=4\\.0" in document
    assert "private-sentinel" not in document
    assert "comment-secret" not in document
    assert "PYPROJECT\\_KEY" in document
    assert "SETUP\\_CFG\\_KEY" in document
    assert "SETUP\\_PY\\_KEY" in document
    assert "REQUIREMENTS\\_KEY" in document
    assert "pyproject\\.toml" in document
    assert "setup\\.cfg" in document
    assert "setup\\.py" in document
    assert "requirements\\-dev\\.txt" in document


def test_workflow_requires_language_if_no_document_language_is_identified(
    tmp_path,
):
    (tmp_path / "app.py").write_text("def run():\n    pass\n", encoding="utf-8")

    with pytest.raises(SyncError) as error:
        DocumentationWorkflow().generate(
            RepositoryInput(str(tmp_path), ReferenceType.WORKING_TREE)
        )

    assert error.value.code is ErrorCode.LANGUAGE_RESOLUTION_FAILED
    assert "--language" in error.value._message


def test_workflow_persists_github_output_into_requested_workspace(tmp_path):
    class FakeGitHubClient:
        token_for_git = None

        def resolve_reference(self, owner, repository, reference_type, reference):
            return GitHubReference("a" * 40, "https://github.com/org/project.git")

    class FakeGitClient:
        def snapshot_remote(self, clone_url, revision, token, *, workspace=None):
            assert workspace is not None
            workspace.mkdir()
            (workspace / "app.py").write_text(
                "def remote_function():\n    pass\n",
                encoding="utf-8",
            )
            (workspace / "README.md").write_text(
                "This project documentation describes the software and its "
                "functions, configuration, and dependencies in detail.",
                encoding="utf-8",
            )
            return workspace

    workspace = tmp_path / "remote-checkout"
    workflow = DocumentationWorkflow(
        resolver=InputResolver(
            git_client=FakeGitClient(),
            github_client=FakeGitHubClient(),
        )
    )

    output = workflow.generate(
        RepositoryInput(
            "https://github.com/org/project",
            ReferenceType.BRANCH,
            "main",
        ),
        workspace=workspace,
    )

    assert output == workspace / "PROJECT_DOCS.md"
    assert output.is_file()
    assert "remote\\_function" in output.read_text(encoding="utf-8")
