# Pre-Code Design Review: Automated Documentation Sync

## Review scope

Compared [`architecture.md`](./architecture.md) against every Functional
Requirement, Non-Functional Requirement, and Edge Case in
[`requirements.md`](./requirements.md). This is a design review, not an
implementation review. Severity reflects the risk of proceeding to code
without resolving or recording the decision.

### Severity scale

- **High**: Security, correctness, or delivery ambiguity could cause secret
  exposure, incorrect repository content, or a failure to meet a core
  requirement.
- **Medium**: A significant behavior or operational boundary is underspecified
  and could lead to inconsistent implementation or failures at scale.
- **Low**: A detail is mostly covered but needs an explicit implementation
  rule or validation.

## Findings and proposed design decisions

### DR-01 — Environment and configuration secrets can leak through diagnostics

**Severity: High**  
**Requirements:** FR-6, FR-7; NFR-2; Edge Cases 9-10.

The architecture says values are discarded before entering the metadata model
and that diagnostics must not expose credentials. It does not define the
boundary before that point. A parser exception, debug log, traceback, file
preview, or generic configuration extractor could include raw `.env` or
configuration lines and values. It also does not specify whether raw file
contents are retained in intermediate objects or temporary files.

**Proposed decision:** Parse environment files as streams of lines and extract
only validated variable names. Do not log raw file contents, parser input,
environment values, or exception messages that may embed them. Convert
low-level exceptions into sanitized diagnostics containing the path and safe
reason only. Apply an allowlist to fields copied into the document, and treat
secret-like values in source/configuration files as sensitive even when they
are not in `.env` files. Add a test fixture with unique sentinel secrets and
assert that none appear in the document, logs, or surfaced errors.

### DR-02 — GitHub authentication, permissions, and API rate limits are underspecified

**Severity: High**  
**Requirements:** FR-1 to FR-3, FR-12 to FR-13; NFR-3; Edge Cases 7-8.

The input resolver accepts authentication options but does not choose a
credential source, define permissions, or describe GitHub API usage. Repository
tree analysis can generate excessive API requests, hit rate limits, or expose
tokens in command-line arguments and logs. A rate-limit response is not
currently distinguished from an access failure.

**Proposed decision:** Put GitHub operations behind a dedicated client
interface. Use Git transport for bulk checkout/content where practical and
reserve API calls for reference/PR resolution. Obtain credentials from a
supported credential provider or protected environment/Actions secret; never
put tokens in command-line arguments, URLs, generated files, or logs. Grant
only required read permissions unless a separately approved publishing
feature needs more. Observe GitHub rate-limit and `Retry-After` information,
use bounded retries with backoff for transient/network and rate-limit
responses, and fail clearly when exhausted. Do not retry invalid credentials
or denied access as if they were transient. Include a distinct, sanitized
rate-limit error category and test pagination/retry behavior.

### DR-03 — Remote output publication and the post-merge source revision are unresolved

**Severity: High**  
**Requirements:** FR-2, FR-8, FR-12; NFR-3.

The architecture explicitly does not commit or push generated changes. The
requirements require root output and a post-merge trigger, but do not say
whether generated documentation must be persisted back to GitHub. The workflow
also does not say whether it scans the merged base revision or the PR head
revision. A moving branch name could resolve to different content between
trigger and checkout.

**Proposed decision:** Pin the workflow input to an immutable commit SHA from
the merge event and explicitly decide whether the intended content is the
merge result or the PR head. Keep generation separate from publication.
Until the project owner approves persistence behavior, write only to the
checkout and do not grant write permissions or push automatically. If
persistence is required, approve a separate commit/PR strategy, permissions,
loop prevention, and conflict handling.

### DR-04 — Timestamp conflicts with strict byte-for-byte determinism

**Severity: High**  
**Requirements:** FR-9; NFR-4 and NFR-6.

The architecture correctly notes that a refreshed timestamp changes the
document, so identical repository input cannot produce byte-identical output
across different run times while also recording the last synchronization time.
The requirements do not explicitly define this exception.

**Proposed decision:** Define determinism as stable extracted content,
ordering, and formatting for the same repository snapshot, with the
synchronization timestamp as the sole run-dependent field. Use an injectable
clock in tests and ensure timezone conversion is explicit and timezone-aware.
Confirm this interpretation before treating NFR-4 as satisfied.

### DR-05 — File traversal has no resource or containment policy

**Severity: Medium**  
**Requirements:** FR-4 to FR-7; NFR-3 and NFR-5; Edge Cases 5-6.

The scanner has no stated policy for very large files, deep trees, symlinks,
special files, encoding failures, or files outside the repository reached
through links. Whole-file reads could exhaust memory or make a large
repository impractical. Binary detection and "required for analysis" are not
defined, so implementations may skip different files or fail inconsistently.

**Proposed decision:** Traverse in stable order, exclude repository metadata
and generated output from source analysis, and do not follow symlinks outside
the resolved repository root. Detect binary/special files before text parsing.
Use streaming or bounded reads and define an explicit maximum-file/resource
policy before implementation; do not silently omit a file needed for a
required field. If a required file cannot be processed within that policy,
stop with a sanitized path-specific error. Make the policy and skipped-file
reporting testable without inventing a numeric limit in this review.

### DR-06 — Error contract and output replacement need stronger guarantees

**Severity: Medium**  
**Requirements:** NFR-3; Edge Cases 1, 5, 7-8; FR-8.

The architecture lists error categories but does not define a stable error
model or exact messages for authentication, access, file, parsing, generation,
and reference failures. Reporting an operating-system or parser reason
verbatim could disclose file content or credentials. Directly replacing the
output could leave a partial document after a crash.

**Proposed decision:** Use typed internal errors mapped to stable CLI/automation
error codes and sanitized messages. Include the operation and affected path
or reference, but not raw content, credentials, or unsafe upstream response
bodies. Preserve the required empty-repository wording. Write to a temporary
file in the repository root, flush/close it, then atomically replace only
`design_document.md`; on failure, retain the previous document and report the
write failure. Do not convert a fatal scan failure into a partially successful
document.

### DR-07 — Extraction coverage and missing-field semantics need a contract

**Severity: Medium**  
**Requirements:** FR-4 to FR-7, FR-10; Edge Cases 2-4 and 10.

The architecture names metadata categories, but does not define which project
and configuration files are recognized, how Python/Robot Framework APIs are
identified, which comment syntaxes or alternate environment filenames are
supported, or how ambiguity is handled. "Missing metadata" is addressed, but
missing source files and missing descriptions are not explicitly mapped to
document fields.

**Proposed decision:** Define a supported-input matrix and extractor contracts
before implementation. Each required output field should have a deterministic
source precedence and a `Not Found` result when applicable data is absent.
Distinguish absent files/fields (render `Not Found`) from present but
unreadable or invalid required files (fail with the path and reason). Preserve
comment-derived and alternate-file variable names without ever including
values.

### DR-08 — Documentation language behavior is not specified

**Severity: Medium**  
**Requirements:** FR-15; Acceptance Criterion 14.

The architecture prohibits translations but does not define how the
repository's documentation language is identified or preserved when existing
documentation is absent or mixed-language.

**Proposed decision:** Do not translate extracted text or create language
variants. Before implementation, agree on a language-preservation rule, such
as following the existing root documentation language where identifiable.
Do not silently choose a new language when the repository provides no clear
signal; surface that policy as an explicit project decision.

### DR-09 — The source-file immutability boundary needs enforcement

**Severity: Medium**  
**Requirements:** FR-8, FR-14; NFR-5.

The architecture says the writer changes only the documentation file, but
does not define how that boundary is enforced for symlinked output paths,
temporary checkouts, or failure cleanup. A path escape or an output path that
aliases a source file could violate the no-source-edits requirement.

**Proposed decision:** Resolve and validate the output target against the
repository root; reject unsafe paths and do not follow an output symlink
outside the root. Keep temporary data outside tracked source paths and clean
it on completion/failure. Test that representative source files remain
byte-for-byte unchanged and that only the designated documentation file is
written.

### DR-10 — Git Hook lifecycle and failure behavior are not defined

**Severity: Low**  
**Requirements:** FR-13; NFR-3.

The architecture provides a post-merge entry point but does not explain how
the hook is distributed or installed, whether existing hooks are preserved,
or what happens when generation fails during a local merge.

**Proposed decision:** Package/document an opt-in hook integration that invokes
the CLI and never overwrites an existing user hook. Define whether a
documentation failure should affect the completed merge; do not make a local
hook silently rewrite source files or obscure the CLI error.

## Requirement-by-requirement coverage

Status reflects whether the current architecture gives a sufficient design
direction, not whether the requirement has been implemented.

### Functional Requirements

| ID | Coverage | Review |
| --- | --- | --- |
| FR-1 | Partial | Local path and GitHub URL are covered. Credential safety and remote workspace behavior need DR-02 and DR-03. |
| FR-2 | Partial | Working tree, branch, commit, and PR head are named; exact PR resolution and immutable post-merge revision need DR-03. |
| FR-3 | Partial | Authentication is accepted but credential sources, permissions, and secret handling need DR-02. |
| FR-4 | Partial | Python and Robot Framework analyzers are proposed; supported inputs and traversal/resource limits need DR-05 and DR-07. |
| FR-5 | Partial | All requested metadata categories are listed; extraction sources, precedence, and API detection need DR-07. |
| FR-6 | Partial | `.env` and comments are covered; logging, exception, and intermediate-data leak paths need DR-01. |
| FR-7 | Partial | Alternate files and comments are covered; supported filename/comment syntax needs DR-07. |
| FR-8 | Partial | Root `design_document.md` replacement is covered; atomicity and remote persistence need DR-03, DR-06, and DR-09. |
| FR-9 | Covered with caveat | IST is specified; timezone-aware implementation and determinism interaction need DR-04. |
| FR-10 | Partial | `Not Found` is specified generally; per-field semantics and missing configuration-file mapping need DR-07. |
| FR-11 | Partial | CLI is present; argument contract and stable error/exit behavior need DR-06. |
| FR-12 | Partial | Merged-PR gate is specified; scanned revision, permissions, retries, and publication need DR-02 and DR-03. |
| FR-13 | Partial | GitHub Actions and Git Hook entry points are present; hook lifecycle needs DR-10. |
| FR-14 | Partial | No source edits are stated; enforceable write boundary needs DR-09. |
| FR-15 | Partial | Translation is prohibited; preserving/identifying the repository documentation language needs DR-08. |

### Non-Functional Requirements

| ID | Coverage | Review |
| --- | --- | --- |
| NFR-1 | Partial | Consistent Markdown is intended; templates, escaping, and formatting validation are not specified. |
| NFR-2 | Partial | Values are excluded from the model/document, but log, exception, and broader configuration leak paths need DR-01. |
| NFR-3 | Partial | Failure categories are listed; typed sanitized errors and atomic output need DR-06. |
| NFR-4 | Partial / conflict | Stable ordering is proposed, but the refreshed timestamp prevents byte-identical output; resolve via DR-04. |
| NFR-5 | Partial | Writer is intended to change only the generated doc; enforce the boundary per DR-09. |
| NFR-6 | Covered with caveat | IST is specified; implementation and test policy are in DR-04. |

### Edge Cases

| ID | Coverage | Review |
| --- | --- | --- |
| Edge 1 | Covered with caveat | Exact proposed message is present. Ensure it is emitted consistently by the CLI and automation (DR-06). |
| Edge 2 | Partial | Missing metadata maps to `Not Found`; explicitly map absent source files to each applicable field (DR-07). |
| Edge 3 | Partial | Missing configuration metadata maps to `Not Found`; define recognized configuration files and field mapping (DR-07). |
| Edge 4 | Partial | Missing metadata is covered generally; descriptions need explicit field-level behavior (DR-07). |
| Edge 5 | Partial | Path and reason are required; sanitize diagnostics and define traversal behavior (DR-05, DR-06). |
| Edge 6 | Partial | Skip-when-possible behavior is present; classify required files and bound large-file handling (DR-05). |
| Edge 7 | Partial | Authentication/access failures are distinguished; exact sanitized error contract and rate-limit distinction need DR-02 and DR-06. |
| Edge 8 | Partial | Reference failures are named; stable error mapping and PR-head resolution need DR-03 and DR-06. |
| Edge 9 | Partial | Value exclusion is stated; enforce it across parsers, logs, and errors (DR-01). |
| Edge 10 | Covered | The environment-variable section is explicitly `Not Found` when no names are discovered. |

## Decisions required before implementation

1. Approve the timestamp exception to byte-for-byte determinism.
2. Decide whether generated output from GitHub execution is committed, opened
   as a pull request, uploaded as an artifact, or left only in the checkout.
3. Define which immutable revision a merged-PR run scans.
4. Approve credential sources and minimum GitHub permissions, including
   whether any write access is needed.
5. Define supported metadata/configuration files, API detection, alternate
   environment-file names, and comment syntax.
6. Approve resource limits and the behavior for oversized files required for
   extraction.
7. Define how the repository's existing documentation language is preserved.
8. Define the Git Hook installation and failure policy.

## Review conclusion

The architecture is a useful component-level starting point, but is not yet
ready to implement without design decisions. Resolve the High-severity
findings first, especially secret-safe diagnostics (DR-01), GitHub auth and
rate limiting (DR-02), remote publication and revision selection (DR-03), and
the determinism/timestamp contract (DR-04). The Medium and Low findings
should be converted into explicit extractor, file-handling, and operational
contracts before coding.
