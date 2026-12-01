# System Architecture: Automated Documentation Sync

## 1. Purpose and scope

This document proposes a Python architecture for the requirements in
[`requirements.md`](./requirements.md). The system scans a local repository or
a GitHub repository reference, extracts documentation metadata for Python and
Robot Framework projects, and generates `design_document.md` in the repository
root.

The tool does not execute repository code, edit source files, expose
environment-variable values, or generate translations.

## 2. High-level architecture

```text
CLI / GitHub Actions / Git Hook
                |
         Workflow coordinator
                |
          Input resolver
       /                  \
 Local repository     GitHub repository
       \                  /
          Repository scanner
                |
        Metadata extractors
                |
       Normalized metadata model
                |
        Markdown renderer
                |
          Output writer
                |
       <repository root>/design_document.md
```

The CLI, GitHub Actions workflow, and Git Hook are entry points into the same
workflow. They do not implement separate scanning or rendering logic.

## 3. Components

### Entry points

- **CLI**: Accepts a local repository path or GitHub URL, the requested
  working tree, branch, commit, or pull-request-head reference, and
  authentication options. It reports failures and returns a non-zero exit
  status when the workflow cannot complete.
- **GitHub Actions**: Invokes the CLI after a pull request is closed and only
  proceeds when GitHub reports that it was merged.
- **Git Hook**: Provides a post-merge hook entry point that invokes the same
  CLI workflow.

### Workflow coordinator

Coordinates input resolution, scanning, extraction, rendering, and writing.
It passes errors to the CLI or automation entry point rather than converting
failures into successful-looking output.

### Input resolver

- Validates local paths and prepares the requested working-tree input.
- Resolves GitHub URLs and requested branches, commits, or pull-request heads.
- Uses caller-provided authentication for private repositories; credentials
  are not stored in generated documentation.
- Reports authentication, access, and reference-resolution failures
  distinctly.

For remote inputs, the resolver supplies a local checkout/workspace to the
scanner. Writing and persistence of generated changes are handled separately;
this architecture does not assume that the tool commits or pushes changes.

### Repository scanner

Walks the selected repository tree and provides supported text files to
extractors. It avoids executing project code. Binary and unsupported files
are skipped when they are not required for analysis. If a required file cannot
be processed, the failure identifies the path and reason.

An empty repository fails with the exact message:

```text
No repository content was found.
```

### Metadata extractors

Focused extractors analyze Python, Robot Framework, and relevant project or
configuration files. They collect:

- Project name and version
- Dependencies
- Environment-variable names
- Exposed API routes and functions
- Project and directory structure
- Configuration metadata

The environment-variable extractor reads `.env` files, alternate environment
files, and comments where variable names are declared. It retains names only;
values are excluded before data enters the normalized metadata model.

### Normalized metadata model

Stores extracted fields in a format independent of source file formats and
Markdown rendering. Missing metadata and configuration fields are represented
as `Not Found`. When no environment-variable names are found, that section is
also `Not Found`.

### Markdown renderer and output writer

The renderer creates consistently formatted Markdown from the normalized
model. It uses stable ordering for collections and includes the synchronization
timestamp in the `Asia/Kolkata` time zone (IST).

The writer replaces `design_document.md` in the repository root and does not
modify source files. Write and generation errors are reported with the
associated path and reason.

## 4. Data flow

1. An entry point supplies the repository input, reference, and any
   authentication options.
2. The input resolver validates the repository and prepares the selected
   working tree.
3. The scanner enumerates files and passes supported content to the
   appropriate extractors.
4. Extractors populate the normalized metadata model. Environment-variable
   values are discarded; only names are retained.
5. The renderer creates Markdown, substituting `Not Found` for applicable
   missing fields and adding the IST synchronization timestamp.
6. The writer replaces the root `design_document.md`; the workflow reports
   success or a specific failure.

## 5. Error handling

Failures should remain distinguishable and include relevant context:

- Empty repository: `No repository content was found.`
- Invalid reference: identify the requested branch, commit, or pull-request
  head and the resolution reason.
- Authentication or access failure: identify the failed access operation
  without exposing credentials.
- Unreadable file or directory: identify its path and the operating-system
  reason.
- Parsing or generation failure: identify the file or output path and reason.
- Binary or unsupported content: skip it when possible; if processing cannot
  continue, identify the affected path and reason.

Missing metadata is not itself a fatal error; it is rendered as `Not Found`.

## 6. Determinism and privacy

Extracted metadata, section ordering, directory listings, and Markdown
formatting should be deterministic for the same repository content. The
refreshed synchronization timestamp necessarily changes between runs, so
byte-for-byte identical output is not expected when that timestamp is
included.

Environment-variable values and authentication credentials must not be
written to the generated document or included in user-facing diagnostics.
The workflow reads repository content and writes only the generated
documentation file.

## 7. Requirement traceability

| Requirement area | Architecture coverage |
| --- | --- |
| Local and GitHub inputs; working tree and references | CLI and input resolver |
| Private repository access | Input resolver authentication |
| Python and Robot Framework analysis | Repository scanner and metadata extractors |
| Metadata, configuration, and `Not Found` behavior | Extractors and normalized metadata model |
| Environment-variable names without values | Environment-variable extractor and privacy boundary |
| Root documentation file and IST timestamp | Renderer and output writer |
| CLI, GitHub Actions, and Git Hooks | Shared workflow entry points |
| Safe failures and no source edits | Error handling, scanner, and output writer |
| Deterministic output | Stable extraction and rendering order |

## 8. Open behavior to confirm

The requirements specify generating the documentation in the repository root,
but do not specify how generated changes from a remote GitHub checkout are
published. This proposal writes to the checkout's root and does not commit or
push automatically. A commit/push policy should be decided separately if
persistence back to GitHub is required.
