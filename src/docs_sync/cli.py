"""Typer command-line interface for automated documentation sync."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from docs_sync.errors import ErrorCode, ErrorHandler, SyncError
from docs_sync.models import ReferenceType, RepositoryInput
from docs_sync.workflow import DocumentationWorkflow

app = typer.Typer(add_completion=False, help="Generate repository documentation.")


@app.callback()
def cli_callback() -> None:
    """Documentation synchronization commands."""


@app.command("generate")
def generate(
    source: Annotated[
        str,
        typer.Option("--source", help="Local repository path or GitHub HTTPS URL."),
    ],
    working_tree: Annotated[
        bool,
        typer.Option("--working-tree", help="Scan the local working tree."),
    ] = False,
    branch: Annotated[
        str | None,
        typer.Option("--branch", help="Resolve a branch or named Git ref."),
    ] = None,
    commit: Annotated[
        str | None,
        typer.Option("--commit", help="Resolve an immutable commit."),
    ] = None,
    pull_request_head: Annotated[
        str | None,
        typer.Option("--pull-request-head", help="Resolve a GitHub pull request number."),
    ] = None,
    language: Annotated[
        str | None,
        typer.Option("--language", help="Optional document language."),
    ] = None,
    workspace: Annotated[
        Path | None,
        typer.Option(
            "--workspace",
            help="New local directory for a persistent GitHub repository snapshot.",
        ),
    ] = None,
) -> None:
    selections = sum(
        (
            working_tree,
            branch is not None,
            commit is not None,
            pull_request_head is not None,
        )
    )
    if selections != 1:
        error = SyncError(
            ErrorCode.REFERENCE_RESOLUTION_FAILED,
            "Select exactly one of --working-tree, --branch, --commit, or --pull-request-head.",
        )
        ErrorHandler().write(error)
        raise typer.Exit(code=1)

    if working_tree:
        reference_type = ReferenceType.WORKING_TREE
        reference = None
    elif branch is not None:
        reference_type = ReferenceType.BRANCH
        reference = branch
    elif commit is not None:
        reference_type = ReferenceType.COMMIT
        reference = commit
    else:
        reference_type = ReferenceType.PULL_REQUEST_HEAD
        reference = pull_request_head

    repository_input = RepositoryInput(
        source=source,
        reference_type=reference_type,
        reference=reference,
    )
    try:
        DocumentationWorkflow().generate(
            repository_input,
            language=language,
            workspace=workspace,
        )
    except SyncError as error:
        ErrorHandler().write(error)
        raise typer.Exit(code=2 if error.code.value == "INPUT_RESOLUTION_FAILED" else 1)


def main() -> int:
    try:
        app()
        return 0
    except typer.Exit as exit_error:
        return int(exit_error.exit_code or 0)


if __name__ == "__main__":
    raise SystemExit(main())
