# System Architecture: Automated Documentation Sync

## 1. Purpose and scope

This document defines the Python architecture for the requirements in
[`requirements.md`](./requirements.md). The system scans a local repository or
a GitHub repository reference, extracts documentation metadata for Python and
Robot Framework projects, and generates `Project_DOCS.md` in the repository
root.

The tool does not execute repository code, modify source files, expose
environment-variable values, or translate documentation. For a merged pull
request, the GitHub Actions workflow commits and pushes only a changed
`Project_DOCS.md` to the pull request's base branch. The local Git Hook runs
the CLI after merge and leaves the generated file in the local working tree.

## 2. High-level architecture

```text
CLI / GitHub Actions / Opt-in Git Hook
                  |
          Workflow coordinator
                  |
   Input resolver <-> GitHub client
       /                      \
 Local working tree       GitHub checkout
       \                      /
          Bounded repository scanner
                  |
     Static metadata extractors
                  |
       Normalized metadata model
                  |
        Markdown renderer
                  |
     Safe atomic output writer
                  |
      <repository root>/Project_DOCS.md
```

All entry points invoke the same workflow and share reference resolution,
scanning, extraction, rendering, and error handling.

## 3. Components

### Entry points

- **CLI**: Accepts a local repository path or GitHub URL and an explicit
  working-tree, branch, commit, or pull-request-head reference. An optional
  `--language` selects the documentation language when repository documents
  do not provide an unambiguous signal. Authentication credentials are read
  from a supported credential provider or protected environment variable
  (`GITHUB_TOKEN` or `GH_TOKEN`), never from command-line arguments or an
  embedded URL. GitHub URL inputs also require `--workspace` pointing to a
  new, non-existing directory so the snapshot and generated document persist
  after the command completes; local inputs reject this option. The CLI
  reports a stable error code and sanitized message, and returns a non-zero
  exit status on failure.
- **GitHub Actions**: Runs on a pull-request `closed` event and proceeds only
  when the event reports `merged == true`. It checks out the latest base branch
  head, verifies that the merge-result SHA from the event is an ancestor, and
  pins scanning to that checked-out SHA. It uses `contents: write` only for
  committing a changed `Project_DOCS.md`; it stages and commits no other path.
  Pushes use the workflow token and do not bypass branch protection. The
  workflow has no `push` trigger, preventing its own documentation commit
  from starting another documentation-sync run.
- **Git Hook**: Provides an opt-in post-merge integration that scans the
  resulting local `HEAD` and generates `Project_DOCS.md` in the working tree.
  It does not create a commit. Installation must preserve any existing hook
  and must not replace it. A generation failure is reported after the merge;
  it does not attempt to undo or obscure the completed merge.

### Workflow coordinator

Coordinates input resolution, scanning, extraction, rendering, and writing.
It allows fatal errors to stop generation; it does not produce a success-shaped
partial document after a required operation fails.

### Input resolver and GitHub client

- Validate local paths and prepare the requested working tree.
- Resolve GitHub URLs and requested branches, commits, and pull-request heads.
  Pull-request metadata is resolved to an immutable SHA before checkout; for
  forked pull requests, fetch from the validated head-repository origin.
- Use Git transport for bulk repository checkout/content and the GitHub API
  only for operations that require PR/reference metadata.
- Use read-only GitHub API calls for reference resolution. For CLI use, obtain
  credentials from the environment or a credential provider. Never put tokens
  in arguments, URLs, logs, diagnostics, or generated documentation. The
  Actions workflow separately grants `contents: write` to push its
  documentation-only commit.
- Observe GitHub rate-limit headers and `Retry-After`. Retry transient network,
  server, and rate-limit failures only within a finite retry budget, using
  bounded backoff. Do not retry invalid credentials or denied access as
  transient failures. Use at most three attempts per request, honoring
  `Retry-After` within the request's bounded retry deadline. Exhausted rate
  limits have a distinct error category.

The resolver supplies a local checkout/workspace to the scanner. Temporary
checkout data is cleaned up on completion and failure. GitHub API requests
remain read-only; the workflow's narrowly scoped Git push is the only remote
write. For CLI GitHub URL inputs, the caller-provided `--workspace` is the
persistent publication root. The resolver stages the snapshot beside the
requested path and publishes it there only after a successful export; an
existing destination is never overwritten.

### Repository scanner

Walks the selected tree in stable path order and supplies supported text files
to extractors. It never executes project code. It excludes `.git` internals
and the generated `Project_DOCS.md` from analysis, recognizes binary and
special files before text parsing, and does not follow symlinks. All resolved
input paths must remain within the repository root.

The supported analysis inputs are:

| Purpose | Supported inputs |
| --- | --- |
| Python source and functions/routes | `*.py` |
| Robot Framework suites, resources, and keywords | `*.robot`, `*.resource` |
| Python project metadata/configuration | `pyproject.toml`, `setup.cfg`, `setup.py`, `requirements*.txt` |
| Environment-variable declarations | `.env`, `.env.*`, `*.env`, and assignment-style comments in supported source/configuration files |

`setup.py` is parsed statically and never executed. Python function and route
analysis uses syntax trees; recognized route declarations are static
`@app.route`/`@router.route` and HTTP-method decorators with literal paths.
Dynamic route values are not evaluated. Environment declarations accept
`NAME=value` and `export NAME=value` forms; only valid variable names are
retained. Other file formats are unsupported unless this matrix is explicitly
updated.

Environment files are processed line by line. Readers process files
sequentially and bound per-file memory use. A supported file over 16 MiB is
considered required but over budget and fails with a path-specific error;
non-required binary or unsupported files are skipped. A supported file that
is binary, unreadable, or syntactically invalid fails with its path and safe
reason instead of being silently omitted. Directory and file order is stable.

An empty repository fails with the exact message:

```text
No repository content was found.
```

### Metadata extractors

Static extractors analyze the supported inputs listed in the scanner contract.
They do not import or execute project modules. They collect:

- Project name and version
- Dependencies
- Environment-variable names
- Exposed API routes and functions/keywords
- Project and directory structure
- Configuration metadata

Python functions and statically recognizable route declarations are
discovered through syntax analysis. Robot Framework keyword definitions are
read statically. For duplicate metadata, source precedence is
`pyproject.toml`, then `setup.cfg`, then statically literal `setup.py` values;
dependency declarations from supported requirements files are merged and
deduplicated in sorted order. The extractors do not infer unavailable values
by executing project code. Fields that cannot be established statically are
`Not Found`.

Environment-variable names are extracted from `.env` files, supported
alternate environment files, and comments in supported source/configuration
files. The parser retains only validated variable names. It never passes raw
environment-file lines or values into the metadata model, logs, or diagnostics.
Configuration extraction uses an allowlist of documentable fields; values
identified as secret-bearing are excluded.

### Normalized metadata model

Stores only normalized, documentable metadata, independently of source file
formats and Markdown rendering. Missing source files, configuration files,
descriptions, and metadata map to `Not Found` for each applicable output
field. If no environment-variable names are found, that section is `Not
Found`. A present but unreadable or invalid required file is an error, not a
missing-field fallback.

### Markdown renderer

Renders a fixed Markdown structure with escaped text and consistent formatting.
It uses stable ordering for all collections. It preserves the language of the
repository's existing documentation where identifiable: use the existing
`Project_DOCS.md` language when replacing a prior generated document,
otherwise inspect root `README.md` and then other root Markdown files in
lexical order. If no single language can be identified, the caller must
provide `--language`; otherwise generation fails with a language-resolution
error. The selected language controls document headings and explanatory
labels. It does not translate source text or generate additional language
variants.

The synchronization time is timezone-aware and rendered in
`Asia/Kolkata` (IST). The clock is injectable for deterministic tests.
The supported output languages are English, Spanish, French, and German.
Language identification checks only the prioritized root Markdown documents,
skips samples shorter than 80 characters, and accepts a detected language only
when its confidence is at least 0.70. If no supported language is identified,
the caller must pass one of the supported languages through `--language`.
For an immutable local branch or commit reference, the timestamp comes from
that commit's committer time. Working-tree and remote GitHub inputs use the
current clock.

### Safe atomic output writer

Writes only `Project_DOCS.md` in the repository root. It validates that the
resolved output path remains inside that root and rejects unsafe symlink/path
escapes. It writes to a temporary file in the same directory, flushes and
closes it, then atomically replaces the target. A failed write leaves the
previous document intact. Temporary files are cleaned up on failure.

The writer does not edit source files. For GitHub Actions, a separate commit
step stages only `Project_DOCS.md` and pushes it to the base branch if and
only if that file changed.

## 4. Data flow

1. An entry point supplies a repository input, an explicit reference, and
   optional credential-provider configuration.
2. The resolver validates the input. GitHub references are resolved to an
   immutable SHA and checked out using Git transport.
3. The scanner traverses the repository in stable order, applying containment,
   binary/special-file detection, and resource policies.
4. Static extractors populate the normalized metadata model. Environment
   values and secret-bearing configuration values are excluded at extraction.
5. The renderer emits the fixed Markdown structure, using `Not Found` for
   applicable absent data and adding the IST timestamp.
6. The writer atomically replaces the root `Project_DOCS.md`.
7. After successful generation, the merged-PR workflow commits and pushes
   only `Project_DOCS.md` when it differs from the checked-out version. Other
   entry points leave the generated file in the working tree.
8. The entry point reports success or a sanitized, categorized failure.

## 5. Error handling and diagnostics

Internal failures use typed categories, mapped to stable CLI/automation error
codes and messages. Diagnostics include the failed operation and affected
path or reference, plus a safe reason. They never include raw file contents,
environment values, credentials, parser input excerpts, or unsanitized
upstream response bodies. Low-level exceptions are translated at the
workflow boundary; stack traces and debug logs must not serialize sensitive
input.

Required exact behavior and categories:

- Empty repository: `No repository content was found.`
- Missing optional metadata/configuration: render `Not Found`; do not fail.
- Invalid branch, commit, or pull-request head: reference-resolution error
  identifying the requested reference.
- Invalid authentication or denied repository access: distinct
  authentication/access error without credential material.
- Rate limit exhausted: distinct rate-limit error, including a safe retry
  indication when available.
- Unreadable/inaccessible file or directory: stop and identify its path and
  sanitized operating-system reason.
- Required binary, unsupported, or over-budget file: stop and identify its
  path and reason. Non-required binary/unsupported files are skipped.
- Parsing or generation failure: identify the associated file or output path
  and safe reason.

A fatal scan or write failure does not replace the previous generated
document with partial output.

## 6. Determinism, privacy, and file safety

For the same repository snapshot, extraction results, field precedence,
collection order, directory listing, and Markdown formatting are deterministic.
For immutable local branch and commit inputs, the commit timestamp is stable, so
repeated generation produces byte-identical documents. The synchronization
timestamp remains the only run-dependent field for working-tree and remote
GitHub inputs. Tests verify exact repeatability for a fixed commit and use an
injected clock for deterministic working-tree timestamp checks.

The scanner does not execute code, follow symlinks, or read outside the
repository root. The writer changes only the designated documentation file;
the automation commit stages only that file.
Environment values, credentials, and secret-bearing configuration values are
excluded from the model, output, logs, and diagnostics. Tests use sentinel
secret values and assert they are absent from generated Markdown, logs, and
surfaced errors.

## 7. Operational policies

- **Rate limits**: Use API calls only when required; honor GitHub rate-limit
  metadata and `Retry-After`; retry transient and rate-limit errors for at
  most three attempts per request within a bounded deadline. Authentication
  and authorization failures are terminal.
- **Dependency audit**: A read-only GitHub Actions workflow runs on pushes and
  pull requests, installs the pinned project/test dependencies, and audits the
  resulting environment with a pinned `pip-audit` version.
- **File/resource limits**: Apply the same documented per-file/resource budget
  to CLI, Actions, and hook runs. The maximum supported input file size is
  16 MiB. Stream line-oriented inputs and process files sequentially. Do not
  silently omit a required file that exceeds the policy; fail with a
  sanitized, path-specific error.
- **Git Hook lifecycle**: Installation is opt-in and non-destructive. The
  hook invokes the CLI after merge and reports failures without attempting to
  roll back a completed merge.
- **Remote output**: GitHub URL CLI runs require a new explicit
  `--workspace`; snapshot and generated output persist at that path. On a
  successfully merged pull request, the workflow pushes a commit containing
  only `Project_DOCS.md` when the generated file changed. Local CLI and Git
  Hook runs do not commit automatically. Branch protection is not bypassed; a
  rejected push is reported as a workflow failure.

## 8. Requirement traceability

| Requirement area | Architecture coverage |
| --- | --- |
| Local/GitHub inputs, working tree, branches, commits, PR heads | CLI and input resolver |
| Private repository access and API limits | Credential providers and GitHub client |
| Python and Robot Framework analysis | Static metadata extractors |
| Metadata, configuration, and `Not Found` behavior | Extractors and normalized model |
| Environment-variable names without values | Line-oriented extractor and diagnostics boundary |
| Root documentation file and IST timestamp | Renderer, atomic output writer, and merged-PR commit step |
| CLI, merged-PR GitHub Actions, and Git Hooks | Shared workflow entry points |
| Safe failures and source immutability | Typed errors, scanner boundaries, and output writer |
| Deterministic output | Stable extraction/rendering; timestamp is the sole exception |
| Large, binary, unsupported, and inaccessible files | Scanner resource and error policies |

## 9. Implementation decisions

The following decisions are part of this blueprint:

1. A merged-PR Actions run checks out the latest base-branch head, verifies
   the merge-result SHA from the event is in its history, and scans that
   checkout's immutable SHA. An explicit CLI PR-head request resolves to that
   head's immutable SHA instead.
2. The merged-PR workflow commits and pushes only a changed
   `Project_DOCS.md`; local CLI and hook runs do not commit.
3. GitHub API reads are rate-limit aware and use protected credentials.
   Actions pushes use the workflow token with `contents: write`; no permission
   is used to bypass branch protections.
4. Git is used for bulk checkout; the API is reserved for reference/PR
   resolution and is rate-limit aware.
5. Determinism excludes only the required synchronization timestamp.
6. Secret-safe extraction and sanitized diagnostics apply to all source and
   configuration inputs, not only `.env` files.
7. The output writer is constrained to an atomic replacement of the root
   `Project_DOCS.md`; the workflow stages only this path.
8. Hook installation is opt-in and must preserve any pre-existing hook.
9. The supported-file matrix and extraction precedence in this document are
   the initial supported-input contract. Expanding it requires updating the
   contract and its tests.
10. The maximum supported input file size is 16 MiB; a required supported file
    above that limit fails rather than being ignored.
11. Documentation language follows the existing generated document, then root
    documentation precedence, then explicit `--language`; ambiguous or
    unresolvable language is an error, not a translation fallback.
