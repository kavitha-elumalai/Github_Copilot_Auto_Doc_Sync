## Summary

Automated Documentation Sync provides a Python CLI that statically analyzes Python and Robot Framework repositories and generates deterministic root-level `Project_DOCS.md` with IST timestamps. It combines local and GitHub reference handling, secret-safe bounded processing, and merge-triggered automation to keep project documentation current without executing repository code.

## Changes Made

- `.githooks/post-merge` — added an opt-in post-merge hook template that runs the CLI against the merged commit.
- `.github/prompts/code-review.prompt.md`, `.github/prompts/implement-task.prompt.md` — added repeatable prompts for structured review and phase-based implementation.
- `.github/workflows/dependency-audit.yml` — added read-only dependency advisory scanning on pushes and pull requests.
- `.github/workflows/doc-sync.yml` — added the closed-and-merged pull-request workflow; installs the CLI, verifies the merge SHA, and commits only changed `Project_DOCS.md`.
- `CHANGELOG.md` — documented the v0.1.0 Automated Documentation Sync release and current verification evidence.
- `PR_DESCRIPTION.md` — documented this change set using the required review sections.
- `architecture.md`, `design-review.md`, `impl-plan.md`, `requirements.md` — defined requirements, reviewed security/design decisions, implementation sequencing, and approved behavior.
- `code-review-report.md` — recorded findings and remediation status.
- `e2e-verification-pytest.txt` — refreshed the saved pytest output to match the latest full-suite run.
- `pyproject.toml` — defined the package, Python version, exact-pinned runtime/test dependencies, and pytest configuration.
- `src/github_copilot_auto_doc_sync.egg-info/PKG-INFO`, `src/github_copilot_auto_doc_sync.egg-info/SOURCES.txt`, `src/github_copilot_auto_doc_sync.egg-info/dependency_links.txt`, `src/github_copilot_auto_doc_sync.egg-info/requires.txt`, `src/github_copilot_auto_doc_sync.egg-info/top_level.txt` — recorded generated package metadata and source inventory.
- `src/docs_sync/__init__.py`, `src/docs_sync/__main__.py`, `src/docs_sync/cli.py` — exposed the package and CLI entry point with input validation and safe diagnostics.
- `src/docs_sync/errors.py`, `src/docs_sync/models.py`, `src/docs_sync/limits.py` — added typed errors and metadata contracts, plus bounded input-reading policies.
- `src/docs_sync/scanner.py`, `src/docs_sync/workflow.py`, `src/docs_sync/writer.py` — implemented repository traversal, workflow orchestration, and atomic `Project_DOCS.md` publication.
- `src/docs_sync/parsers/__init__.py`, `src/docs_sync/parsers/python_parser.py`, `src/docs_sync/parsers/robot_parser.py` — added static Python and Robot Framework metadata extraction.
- `src/docs_sync/renderer/__init__.py`, `src/docs_sync/renderer/markdown_renderer.py` — added deterministic Markdown rendering, language resolution, escaping, and IST timestamps.
- `src/docs_sync/resolver/__init__.py`, `src/docs_sync/resolver/git_client.py`, `src/docs_sync/resolver/github_client.py`, `src/docs_sync/resolver/input_resolver.py` — added local/GitHub reference resolution, bounded API retries, safe snapshots, and stable local commit timestamps.
- `src/docs_sync/security/__init__.py`, `src/docs_sync/security/env_sanitizer.py`, `src/docs_sync/security/metadata_sanitizer.py`, `src/docs_sync/security/redactor.py` — added environment-name extraction and fail-closed secret sanitization.
- `tests/e2e/test_cli_end_to_end.py` — verified Python/Robot input, `.env` secret exclusion, environment comments, API routes, missing-field `Not Found`, IST timestamps, byte-identical output for the same commit, workspace-snapshot generation, source preservation, and the exact empty-repository error.
- `tests/unit/resolver/test_github_client.py`, `tests/unit/resolver/test_input_resolver.py` — covered GitHub API behavior, reference validation, retry handling, and workspace resolution.
- `tests/unit/security/test_env_sanitizer.py`, `tests/unit/security/test_redactor.py` — covered secret-safe environment extraction and diagnostic/output redaction.
- `tests/unit/test_errors.py`, `tests/unit/test_models.py`, `tests/unit/test_metadata_sanitizer.py` — covered error contracts, normalized metadata, and safe dependency values.
- `tests/unit/test_python_parser.py`, `tests/unit/test_robot_parser.py`, `tests/unit/test_scanner.py`, `tests/unit/test_workflow.py` — covered static parsing, bounded traversal, configuration extraction, and workflow integration.
- `tests/unit/test_markdown_renderer.py`, `tests/unit/test_writer.py` — covered deterministic rendering, language labels, IST formatting, and safe atomic writes.

## Test Evidence

Command: `.venv\Scripts\python.exe -m pytest -v`

Exact pytest result:

```text
============================ 102 passed in 29.41s =============================
```

The complete 112-line verbose terminal output is saved in
[`e2e-verification-pytest.txt`](./e2e-verification-pytest.txt).

`uv build` result:

```text
warning: sdist: standard file not found: should have one of README, README.rst, README.txt, README.md
Successfully built dist\github_copilot_auto_doc_sync-0.1.0.tar.gz
Successfully built dist\github_copilot_auto_doc_sync-0.1.0-py3-none-any.whl
```

## Known Limitations

- Metadata unavailable from supported static inputs is rendered as `Not Found`.
- Dynamic runtime route evaluation and human translation of repository documentation are out of scope.
- GitHub URL inputs require a new explicit `--workspace` directory for persistent output.
- Working-tree and remote GitHub runs use the current clock, so repeated output may differ only in the timestamp; immutable local branch/commit runs use the commit timestamp.
- The latest pytest run had no skipped tests; platform-created symlink traversal was not independently exercised.
- `uv build` succeeded, but emitted the README warning shown above because the repository has no root README file.

## Reviewer Checklist

- [ ] Correctness: requirements, supported edge cases, and failure behavior are covered.
- [ ] Secret redaction: `.env` values and credentials are excluded from generated docs, logs, and errors.
- [ ] IST timestamps: generated synchronization timestamps use the required IST format.
- [ ] `Project_DOCS.md`: verify root output, repeatability apart from timestamp, and documentation-only workflow commits.
