# Code Review Report

## Remediation status

All seven code findings below have been addressed. The full test suite passes:
**101 passed**. Review remediation coverage includes secret sentinels, bounded
and binary metadata inputs, configuration reporting/comments, language
resolution, persistent remote output, and inaccessible directories.

## Findings and resolutions

### [P1] Dependency and configuration values can leak secrets — Resolved

Dependency declarations are normalized to package names and safe version
constraints; direct URLs and option lines are excluded. Project metadata is
accepted only when secret redaction leaves the value unchanged. The workflow
applies these filters before constructing the metadata model.

Tests verify that credential sentinels in requirements and pyproject direct
URLs never appear in generated documentation.

### [P1] GitHub URL generation writes into a temporary directory that is deleted — Resolved

GitHub URL inputs now require `--workspace` pointing to a new directory.
Snapshots are staged beside the destination and persisted there for output;
an existing destination is rejected without being modified.

Tests verify output persistence after generation and refusal to overwrite an
existing workspace.

### [P1] Existing repository documentation language is ignored — Resolved

Language detection follows the documented precedence: existing
`Project_DOCS.md`, root `README.md`, then other root Markdown files in lexical
order. Only English, Spanish, French, and German are supported. A language
must meet the detector confidence threshold; ambiguous or unsupported results
require an explicit `--language`.

Tests cover all four renderer languages, non-English detection, document
precedence, and unresolved-language behavior.

### [P1] Project configuration files bypass the 16 MiB limit — Resolved

Supported metadata files are scanned for binary content and size before
parsing. Text reads enforce the 16 MiB limit and UTF-8 validation. Metadata is
parsed statically; `setup.py` is never executed.

Tests cover oversized and binary configuration files.

### [P2] Configuration files are always rendered as `Not Found` — Resolved

Present root configuration files are populated into the configuration-files
field. Missing files continue to render as `Not Found`.

Workflow tests verify that pyproject, setup, and requirements files appear in
the generated document.

### [P2] Environment names in configuration comments are not extracted — Resolved

Assignment-style comments in supported configuration files are processed by
the name-only environment sanitizer. Comment values are not retained.

Tests verify extraction from pyproject, setup.cfg, setup.py, and requirements
comments while checking that secret sentinels are absent.

### [P2] Unreadable subdirectories may be silently skipped — Resolved

Repository traversal uses explicit `os.scandir()` traversal and turns
inaccessible-directory failures into path-specific typed errors.

A mocked permission failure verifies that scanning stops with the affected
directory identified.

## Dependency safety

Build, runtime, and test dependencies in `pyproject.toml` now use exact version
pins. A read-only GitHub Actions workflow runs `pip-audit` for pushes and pull
requests. No specific known vulnerability was established by the original
static review.
