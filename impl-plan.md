# Implementation Plan: Automated Documentation Sync

## 1. Planning basis

This plan follows [`requirements.md`](./requirements.md) and
[`architecture.md`](./architecture.md). Tasks are ordered by dependency and
grouped into implementation phases. Each task records its priority,
prerequisites, deliverables, verification, and requirement coverage.

The approved output filename is `Project_DOCS.md`. The implementation must
not execute repository code, expose secret values, or modify source files.
Only the merged-PR GitHub Actions workflow publishes output, and it may commit
only `Project_DOCS.md` when that file changes.

### Priority definitions

- **P0 — Foundation/security gate**: required before dependent implementation
  can proceed.
- **P1 — Core capability**: required to satisfy the main scan-and-generate
  workflow.
- **P2 — Integration**: required to satisfy automation and end-to-end
  acceptance criteria.
- **P3 — Final verification**: cross-cutting validation and handoff.

Dependencies use task IDs below. Tasks in the same phase may proceed in
parallel only after their listed prerequisites are complete.

## 2. Dependency-ordered tasks

| ID | Priority | Task | Depends on | Deliverables and verification | Coverage |
| --- | --- | --- | --- | --- | --- |
| T01 | P0 | Establish package and test baseline | — | Establish or reconcile the Python package layout, entry point, and test configuration. Update the existing end-to-end expectations to the approved `Project_DOCS.md` filename and empty-repository message. Verify the package imports and focused test command runs. | FR-8, FR-11; Edge 1 |
| T02 | P0 | Define metadata and error contracts | T01 | Add typed normalized metadata/result models, field-level `Not Found` representation, source/reference models, and typed error categories. Verify absent values are distinguishable from scan/read/parse failures and serialize predictably. | FR-5, FR-10; NFR-3; Edge 1-8, 10 |
| T03 | P0 | Implement secret-safe diagnostics | T02 | Centralize safe diagnostic mapping and logging rules. Raw contents, parser excerpts, environment values, credentials, and unsafe upstream bodies must not be logged or surfaced. Add sentinel-secret tests covering diagnostics and logs. | FR-3, FR-6, FR-7; NFR-2, NFR-3; Edge 7, 9 |
| T04 | P1 | Build bounded repository scanner | T02, T03 | Implement stable traversal, root containment, symlink/special-file handling, binary detection, supported-file classification, `.git` and output-file exclusion, and the 16 MiB limit. Fail with a safe path-specific error for unreadable or required over-budget files; skip non-required binary/unsupported files. Verify ordering, boundaries, and exact empty-repository message. | FR-4, FR-14; NFR-3, NFR-5; Edge 1, 5-6 |
| T05 | P1 | Resolve local repository inputs | T02, T03 | Validate local paths and resolve working-tree, branch, and commit inputs to an immutable local revision/worktree without modifying source files. Verify invalid paths/references, working-tree selection, and source-file preservation. | FR-1, FR-2, FR-14; Edge 5, 8 |
| T06 | P1 | Add GitHub resolver and rate-limit handling | T02, T03, T05 | Resolve GitHub URLs and PR heads to immutable SHAs; for forked PRs, fetch from the validated head repository. Use Git transport for bulk content and the API only for required reference/PR metadata. Read credentials only from protected environment/credential providers. Implement read-only access, at most three attempts per request, bounded backoff, `Retry-After`, and distinct auth/access/rate-limit errors. Verify with mocked GitHub responses; no live credentials in tests. | FR-1 to FR-3; NFR-3; Edge 7-8 |
| T07 | P1 | Extract environment-variable names safely | T03, T04 | Parse `.env`, `.env.*`, `*.env`, assignment-style comments including `export NAME=value`, literal Python `getenv`/`os.environ` references in comments, and Robot Framework `%{NAME}` references. Retain valid names only; never retain or log values. Verify alternate-file and comment cases, no-name `Not Found`, and sentinel absence from output, logs, and errors. | FR-6, FR-7; NFR-2; Edge 9-10 |
| T08 | P1 | Extract project and configuration metadata | T02, T04 | Statically read `pyproject.toml`, `setup.cfg`, `setup.py` literals, and `requirements*.txt`; never execute `setup.py`. Apply the documented source precedence, normalize/deduplicate dependencies, and exclude secret-bearing values. Verify missing files/fields become `Not Found`, parse failures identify the file, and secret sentinels do not leak. | FR-5, FR-10; NFR-2; Edge 3-4, 9 |
| T09 | P1 | Extract Python functions and routes | T02, T04 | Use Python syntax trees to collect functions and statically recognizable `@app.route`, `@router.route`, and HTTP-method routes with literal paths. Do not import or execute modules. Verify public function/route extraction, stable ordering, dynamic-route non-evaluation, invalid syntax errors, and `Not Found` when none are found. | FR-4, FR-5; NFR-3; Edge 2, 4-5 |
| T10 | P1 | Extract Robot Framework metadata | T02, T04 | Parse supported `.robot` and `.resource` files statically for keyword/function-like definitions and relevant project/configuration metadata. Verify comments/environment names, missing source behavior, syntax/read failures, and deterministic results. | FR-4 to FR-7; NFR-3; Edge 2, 4-5, 9-10 |
| T11 | P1 | Assemble normalized repository metadata | T04, T07-T10 | Combine project fields, dependencies, routes/functions/keywords, environment names, configuration fields, and directory structure in the normalized model. Apply field-level `Not Found`, documented precedence, and stable ordering. Verify all metadata sections are populated or explicitly `Not Found`. | FR-5, FR-7, FR-10; Edge 2-4, 10 |
| T12 | P1 | Implement language-aware Markdown renderer | T02, T11 | Render the fixed document structure with escaped Markdown, consistent formatting, and stable collection order. Resolve language using the existing generated document, root documentation precedence, then `--language`; fail clearly if ambiguous. Add timezone-aware IST timestamps using an injectable clock. Verify output fields, escaping, language behavior, and fixed-clock determinism. | FR-5, FR-9, FR-10, FR-15; NFR-1, NFR-4, NFR-6; Edge 2-4 |
| T13 | P1 | Implement safe atomic document writer | T02, T12 | Write only root `Project_DOCS.md`; validate containment and reject unsafe symlink/path escapes. Write a same-directory temporary file and atomically replace the target; retain the old document on failure and clean up temporary files. Verify overwrite behavior, failure safety, and no source-file changes. | FR-8, FR-14; NFR-3, NFR-5 |
| T14 | P1 | Integrate workflow coordinator | T04-T13 | Implement the single workflow used by all entry points: resolve input, scan, extract, normalize, render, and write. Stop on fatal failures without emitting partial success output. Verify the local workflow end to end and error propagation. | FR-1, FR-2, FR-4 to FR-10; NFR-3 to NFR-5 |
| T15 | P1 | Implement CLI interface | T05, T06, T14 | Support local/GitHub source, working tree/branch/commit/PR-head selection, credential-provider use, and optional `--language`. Provide stable exit codes and sanitized diagnostics. Verify help/argument validation, successful generation, invalid inputs, and exact empty-repository behavior. | FR-1 to FR-3, FR-11; NFR-3; Edge 1, 7-8 |
| T16 | P2 | Add merged-PR GitHub Actions workflow | T06, T15 | Trigger on a closed pull request and run only when `merged == true`. Check out the latest base branch head, verify the event merge SHA is an ancestor, and scan that immutable checkout SHA. Grant `contents: write` only for publishing; stage, commit, and push only `Project_DOCS.md` when changed. Serialize runs per base branch, do not bypass branch protection, and verify event gating, SHA checks, permissions, commit scope, no-change behavior, and CLI invocation. | FR-2, FR-3, FR-8, FR-12; NFR-5 |
| T17 | P2 | Add opt-in post-merge Git Hook integration | T05, T15 | Provide an opt-in hook integration that scans local `HEAD`, refuses to overwrite an existing hook, and reports failures without undoing a completed merge. Verify hook invocation, existing-hook preservation, and failure reporting. | FR-2, FR-13, FR-14; NFR-3, NFR-5 |
| T18 | P3 | Complete acceptance and regression verification | T14-T17 | Run focused unit, integration, and end-to-end tests across local Python and Robot repositories, GitHub reference resolution with mocks, missing metadata, unreadable/binary/over-budget files, secret sentinels, deterministic ordering, IST timestamps, atomic writes, and automation gating. Confirm all acceptance criteria and source-file immutability. | FR-1 to FR-15; NFR-1 to NFR-6; Edge 1-10 |
| T19 | P3 | Finalize operator documentation | T15-T18 | Document CLI usage, supported input matrix, credential setup without secrets, GitHub Actions commit behavior, opt-in hook setup, error codes, file-size policy, and local-versus-remote publication behavior. Verify docs agree with the implemented CLI and architecture. | FR-1 to FR-3, FR-11 to FR-13; NFR-3 |

## 3. Logical phases

### Phase 0 — Package, contracts, and security foundation

Complete **T01-T03** first. Align the existing test expectations with the
approved requirements, establish the Python package/test entry points, define
typed data/error contracts, and implement secret-safe diagnostics before
processing repository contents.

### Phase 1 — Repository inputs and safe scanning

Complete **T04-T06**. Build the bounded scanner and local resolver, then add
the GitHub resolver after the shared contracts are stable. GitHub operations
must use immutable SHAs, protected credentials, narrowly scoped write
permission for the documentation commit, and bounded rate-limit handling.

### Phase 2 — Parsers and normalized metadata

After **T04**, implement **T07-T10**. These extractor tasks can run in parallel
once their prerequisites are met. Complete **T11** after all extractors so the
metadata aggregation and `Not Found` rules are tested as a single contract.

### Phase 3 — Renderer and output safety

Complete **T12-T13** after the normalized metadata shape is stable. Keep
timestamp injection separate from extraction so deterministic content can be
tested independently of wall-clock time.

### Phase 4 — Workflow and CLI

Complete **T14-T15**. The coordinator is the single orchestration path; the
CLI is a thin adapter and must not duplicate scan, parse, or render logic.

### Phase 5 — Automation integrations

Complete **T16-T17** in parallel after the CLI and input resolvers are ready.
The Actions workflow is merge-gated and commits only the generated document;
the hook is opt-in and non-destructive.

### Phase 6 — Acceptance, regression, and handoff

Complete **T18-T19**. Do not consider the implementation complete until the
acceptance criteria pass and diagnostics/output have been checked for secret
leaks.

## 4. Dependency outline

```text
T01 -> T02 -> T03
          |      |
          +----> T04 -> T07, T08, T09, T10 -> T11 -> T12 -> T13
          |        \                                 \       /
          +------> T05 -> T06 ------------------------> T14 -> T15
                                                        |       |
                                                        +------> T16
                                                        +------> T17
                                                                 |
                                                    T16, T17 ----> T18 -> T19
```

T05 and T04 can proceed in parallel after T02/T03. T06 depends on the shared
input/error contracts and local resolver shape. Parser tasks T07-T10 can
proceed in parallel after the scanner and metadata/error contracts are ready.

## 5. Completion gates

Implementation is ready for release only when:

1. The generated filename is `Project_DOCS.md` and the empty-repository
   message is exactly `No repository content was found.`
2. The CLI handles local paths and GitHub URLs with supported references,
   including immutable PR-head/merge-result SHAs and private-repository
   credentials supplied outside arguments and URLs.
3. Missing metadata/configuration is rendered as `Not Found`; unreadable or
   invalid required files fail with a safe, path-specific reason.
4. Environment-variable names are preserved from supported environment files
   and comments, and secret values are absent from documents, logs, and
   errors.
5. The generated document contains all required metadata, stable Markdown,
   and a timezone-aware IST timestamp; only the timestamp may vary across
   otherwise identical runs.
6. Only the root documentation file is written; source files remain
   unchanged, and failed writes preserve the previous document.
7. GitHub Actions runs only after a merged pull request, verifies the merge
   SHA is in the checked-out base history, and commits only a changed
   `Project_DOCS.md`; Git Hook installation is opt-in and does not overwrite
   an existing hook.
8. Rate-limit exhaustion, invalid authentication/access, invalid references,
   file-read, parsing, and generation failures have distinct sanitized
   diagnostics.
