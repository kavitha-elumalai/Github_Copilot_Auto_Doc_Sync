# Changelog

## [Unreleased]

### Added

- Added reusable Agentic SDLC agents and prompts for requirements, architecture,
  design review, implementation, QA, hardening, and release review.
- Added an orchestrator skill that gates Phase 12 pull request creation on
  explicit approval and records the actual result in the Phase 13 report.

### Changed

- Updated the seven-point code review prompt to provide a consistent pre-PR
  review workflow.

## [0.1.0] - 2026-12-02 — Automated Documentation Sync

### Added

- A Python CLI that scans Python and Robot Framework repositories and writes
  `Project_DOCS.md` with project metadata, environment-variable names,
  functions/routes, configuration details, directory structure, and IST
  synchronization time.
- Local and GitHub reference resolution, including branch, commit, and
  pull-request-head inputs, bounded API retries, and safe workspace handling.
- Secret redaction, bounded file processing, static parsers, deterministic
  Markdown rendering, and atomic output writing.
- An opt-in Git `post-merge` hook template and a merge-gated GitHub Actions
  workflow that commits only changed `Project_DOCS.md`.
- A read-only dependency-audit workflow, architecture and implementation
  documentation, and unit/end-to-end test coverage.

### Changed

- The implementation and approved design documents were aligned with the
  reviewed security, resource-limit, language-resolution, and remote-output
  decisions.
- Immutable local commit inputs use the commit timestamp so repeat generation
  produces byte-identical documentation.
- Build, runtime, and test dependencies use exact pins; package metadata
  reflects the implemented dependency set.

### Verification

- `.venv\Scripts\python.exe -m pytest -v`: **102 passed in 21.88s**; the
  complete terminal output is saved in `e2e-verification-pytest.txt`.
- `uv build`: succeeded and created the source distribution and wheel. The
  build emitted a warning because the repository has no root README file.
