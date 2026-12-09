## Summary

Automated Documentation Sync provides a Python CLI that statically analyzes Python and Robot Framework repositories and generates deterministic root-level `Project_DOCS.md` with IST timestamps. It combines local and GitHub reference handling, secret-safe bounded processing, and merge-triggered automation to keep project documentation current without executing repository code.

## Changes Made

- `.githooks/post-merge` — added an opt-in post-merge hook template that runs the CLI against the merged commit.
- `Project_DOCS.md` — added the generated root documentation artifact for the project, including metadata and the IST synchronization timestamp.
- `.github/prompts/code-review.prompt.md`, `.github/prompts/implement-task.prompt.md` — added repeatable prompts for structured review and phase-based implementation.
- `.github/workflows/dependency-audit.yml` — added read-only dependency advisory scanning on pushes and pull requests.
- `.github/workflows/doc-sync.yml` — added the closed-and-merged pull-request workflow; installs the CLI, verifies the merge SHA, and commits only changed `Project_DOCS.md`.
- `CHANGELOG.md` — documented the v0.1.0 Automated Documentation Sync release and current verification evidence.
- `PR_DESCRIPTION.md` — documented this change set using the required review sections.
- `architecture.md`, `design-review.md`, `impl-plan.md`, `requirements.md` — defined requirements, reviewed security/design decisions, implementation sequencing, and approved behavior.
- `user-story.md` — recorded the project goal and the documentation-sync user story.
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

Exact pytest terminal output:

```text
============================= test session starts =============================
platform win32 -- Python 3.13.3, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\KavithaElumalai\Documents\Github_Copilot_Auto_Doc_Sync\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\KavithaElumalai\Documents\Github_Copilot_Auto_Doc_Sync
configfile: pyproject.toml
testpaths: tests
collecting ... collected 102 items

tests/e2e/test_cli_end_to_end.py::test_cli_generates_safe_deterministic_python_and_robot_document PASSED [  0%]
tests/e2e/test_cli_end_to_end.py::test_cli_reports_exact_error_for_empty_repository PASSED [  1%]
tests/e2e/test_cli_end_to_end.py::test_cli_generates_document_from_current_workspace_snapshot PASSED [  2%]
tests/unit/resolver/test_github_client.py::test_branch_resolution_uses_read_only_api_and_protected_auth_header PASSED [  3%]
tests/unit/resolver/test_github_client.py::test_pull_request_head_resolves_to_immutable_sha PASSED [  4%]
tests/unit/resolver/test_github_client.py::test_invalid_credentials_are_not_retried PASSED [  5%]
tests/unit/resolver/test_github_client.py::test_unavailable_private_repository_is_access_denied PASSED [  6%]
tests/unit/resolver/test_github_client.py::test_missing_branch_is_a_reference_resolution_error PASSED [  7%]
tests/unit/resolver/test_github_client.py::test_rate_limit_retries_at_most_three_times PASSED [  8%]
tests/unit/resolver/test_github_client.py::test_retry_after_is_honored_for_rate_limited_request PASSED [  9%]
tests/unit/resolver/test_github_client.py::test_retry_after_beyond_deadline_fails_without_sleeping PASSED [ 10%]
tests/unit/resolver/test_github_client.py::test_transient_server_failure_is_retried PASSED [ 11%]
tests/unit/resolver/test_github_client.py::test_invalid_pull_request_reference_is_rejected_before_api_call PASSED [ 12%]
tests/unit/resolver/test_github_client.py::test_oversized_github_metadata_response_is_rejected PASSED [ 13%]
tests/unit/resolver/test_input_resolver.py::test_working_tree_resolution_uses_local_root_without_copying PASSED [ 14%]
tests/unit/resolver/test_input_resolver.py::test_local_branch_resolution_exports_immutable_snapshot PASSED [ 15%]
tests/unit/resolver/test_input_resolver.py::test_local_commit_reference_resolves_to_snapshot PASSED [ 16%]
tests/unit/resolver/test_input_resolver.py::test_empty_non_git_working_tree_is_valid_input PASSED [ 17%]
tests/unit/resolver/test_input_resolver.py::test_invalid_local_reference_reports_reference_error PASSED [ 18%]
tests/unit/resolver/test_input_resolver.py::test_invalid_local_path_reports_input_error PASSED [ 19%]
tests/unit/resolver/test_input_resolver.py::test_local_pull_request_reference_is_rejected PASSED [ 20%]
tests/unit/resolver/test_input_resolver.py::test_remote_url_with_embedded_credentials_is_rejected PASSED [ 21%]
tests/unit/resolver/test_input_resolver.py::test_credential_provider_rejects_header_control_characters PASSED [ 22%]
tests/unit/resolver/test_input_resolver.py::test_github_resolution_uses_validated_head_origin_and_protected_token PASSED [ 23%]
tests/unit/resolver/test_input_resolver.py::test_github_resolution_requires_persistent_workspace PASSED [ 24%]
tests/unit/resolver/test_input_resolver.py::test_git_remote_snapshot_fetches_sha_without_checkout PASSED [ 25%]
tests/unit/resolver/test_input_resolver.py::test_git_remote_snapshot_persists_to_explicit_workspace PASSED [ 26%]
tests/unit/resolver/test_input_resolver.py::test_git_remote_snapshot_refuses_existing_workspace PASSED [ 27%]
tests/unit/resolver/test_input_resolver.py::test_git_errors_redact_tokens_and_encoded_credentials PASSED [ 28%]
tests/unit/security/test_env_sanitizer.py::test_env_file_returns_only_sorted_variable_names PASSED [ 29%]
tests/unit/security/test_env_sanitizer.py::test_comment_extraction_finds_assignments_and_environment_lookups PASSED [ 30%]
tests/unit/security/test_env_sanitizer.py::test_python_comment_extraction_ignores_non_comment_strings PASSED [ 31%]
tests/unit/security/test_env_sanitizer.py::test_missing_environment_file_returns_no_names PASSED [ 32%]
tests/unit/security/test_env_sanitizer.py::test_alternate_environment_filenames_are_supported[.env.production] PASSED [ 33%]
tests/unit/security/test_env_sanitizer.py::test_alternate_environment_filenames_are_supported[production.env] PASSED [ 34%]
tests/unit/security/test_env_sanitizer.py::test_robot_comment_extraction_finds_environment_references PASSED [ 35%]
tests/unit/security/test_env_sanitizer.py::test_environment_file_over_the_input_limit_fails_with_path PASSED [ 36%]
tests/unit/security/test_env_sanitizer.py::test_unreadable_environment_file_has_typed_path_error PASSED [ 37%]
tests/unit/security/test_env_sanitizer.py::test_invalid_python_comment_syntax_reports_safe_parse_error PASSED [ 38%]
tests/unit/security/test_redactor.py::test_redacts_known_values_and_sensitive_assignments PASSED [ 39%]
tests/unit/security/test_redactor.py::test_redacts_url_credentials_and_private_key_blocks PASSED [ 40%]
tests/unit/security/test_redactor.py::test_redacts_non_github_bearer_tokens_in_authorization_headers PASSED [ 41%]
tests/unit/security/test_redactor.py::test_redacts_basic_authorization_credentials PASSED [ 42%]
tests/unit/security/test_redactor.py::test_missing_text_uses_not_found[None] PASSED [ 43%]
tests/unit/security/test_redactor.py::test_missing_text_uses_not_found[] PASSED [ 44%]
tests/unit/security/test_redactor.py::test_missing_text_uses_not_found[ \t\n] PASSED [ 45%]
tests/unit/security/test_redactor.py::test_unsupported_value_fails_without_stringifying_it PASSED [ 46%]
tests/unit/test_errors.py::test_error_handler_redacts_messages_and_context PASSED [ 47%]
tests/unit/test_errors.py::test_sync_error_string_does_not_expose_raw_detail PASSED [ 48%]
tests/unit/test_errors.py::test_error_handler_writes_json_and_returns_input_error_exit_code PASSED [ 49%]
tests/unit/test_errors.py::test_error_handler_suppresses_details_when_redaction_fails PASSED [ 50%]
tests/unit/test_markdown_renderer.py::test_fixed_clock_renders_ist_and_normalized_fields PASSED [ 50%]
tests/unit/test_markdown_renderer.py::test_collection_items_are_markdown_escaped PASSED [ 51%]
tests/unit/test_markdown_renderer.py::test_invalid_clock_value_is_typed_generation_error PASSED [ 52%]
tests/unit/test_markdown_renderer.py::test_unsupported_language_is_typed_language_error PASSED [ 53%]
tests/unit/test_markdown_renderer.py::test_renderer_provides_one_selected_language[en-# Project Documentation] PASSED [ 54%]
tests/unit/test_markdown_renderer.py::test_renderer_provides_one_selected_language[es-# Documentaci\xf3n del proyecto] PASSED [ 55%]
tests/unit/test_markdown_renderer.py::test_renderer_provides_one_selected_language[fr-# Documentation du projet] PASSED [ 56%]
tests/unit/test_markdown_renderer.py::test_renderer_provides_one_selected_language[de-# Projektdokumentation] PASSED [ 57%]
tests/unit/test_markdown_renderer.py::test_existing_markdown_language_detection[Project_DOCS.md-text0-es] PASSED [ 58%]
tests/unit/test_markdown_renderer.py::test_existing_markdown_language_detection[README.md-text1-fr] PASSED [ 59%]
tests/unit/test_markdown_renderer.py::test_existing_markdown_language_detection[notes.md-text2-de] PASSED [ 60%]
tests/unit/test_markdown_renderer.py::test_existing_language_uses_documentation_precedence PASSED [ 61%]
tests/unit/test_markdown_renderer.py::test_existing_language_returns_none_for_short_or_ambiguous_documents PASSED [ 62%]
tests/unit/test_metadata_sanitizer.py::test_dependency_normalization_never_retains_arbitrary_urls[requests>=2.31-requests>=2.31] PASSED [ 63%]
tests/unit/test_metadata_sanitizer.py::test_dependency_normalization_never_retains_arbitrary_urls[sample_pkg[extra]==1.2.3-sample_pkg[extra]==1.2.3] PASSED [ 64%]
tests/unit/test_metadata_sanitizer.py::test_dependency_normalization_never_retains_arbitrary_urls[direct-package @ https://user:password@example.invalid/pkg-direct-package] PASSED [ 65%]
tests/unit/test_metadata_sanitizer.py::test_dependency_normalization_never_retains_arbitrary_urls[credentialed @ https://token:private-sentinel@example.invalid/pkg-credentialed] PASSED [ 66%]
tests/unit/test_metadata_sanitizer.py::test_dependency_normalization_never_retains_arbitrary_urls[--extra-index-url https://user:private-sentinel@example.invalid/simple-None] PASSED [ 67%]
tests/unit/test_metadata_sanitizer.py::test_dependency_normalization_never_retains_arbitrary_urls[https://user:private-sentinel@example.invalid/package.whl-None] PASSED [ 68%]
tests/unit/test_metadata_sanitizer.py::test_dependency_normalization_never_retains_arbitrary_urls[-None] PASSED [ 69%]
tests/unit/test_metadata_sanitizer.py::test_sensitive_metadata_scalars_are_excluded[password=private-sentinel] PASSED [ 70%]
tests/unit/test_metadata_sanitizer.py::test_sensitive_metadata_scalars_are_excluded[https://user:private-sentinel@example.invalid/resource] PASSED [ 71%]
tests/unit/test_metadata_sanitizer.py::test_sensitive_metadata_scalars_are_excluded[Bearer private-sentinel] PASSED [ 72%]
tests/unit/test_metadata_sanitizer.py::test_safe_metadata_text_is_preserved PASSED [ 73%]
tests/unit/test_models.py::test_project_metadata_uses_not_found_for_missing_fields PASSED [ 74%]
tests/unit/test_models.py::test_project_metadata_normalizes_collection_fields_deterministically PASSED [ 75%]
tests/unit/test_models.py::test_repository_input_requires_a_reference_for_named_revisions PASSED [ 76%]
tests/unit/test_models.py::test_working_tree_reference_cannot_include_a_revision PASSED [ 77%]
tests/unit/test_python_parser.py::test_public_functions_and_async_functions_are_sorted PASSED [ 78%]
tests/unit/test_python_parser.py::test_static_route_decorators_are_collected_and_dynamic_routes_skipped PASSED [ 79%]
tests/unit/test_python_parser.py::test_missing_python_file_returns_empty_result PASSED [ 80%]
tests/unit/test_python_parser.py::test_invalid_python_syntax_reports_safe_file_error PASSED [ 81%]
tests/unit/test_python_parser.py::test_binary_python_source_is_unsupported PASSED [ 82%]
tests/unit/test_python_parser.py::test_python_source_over_limit_reports_resource_error PASSED [ 83%]
tests/unit/test_python_parser.py::test_python_parser_rejects_non_path_input PASSED [ 84%]
tests/unit/test_robot_parser.py::test_robot_keywords_test_cases_variables_and_metadata_are_sorted PASSED [ 85%]
tests/unit/test_robot_parser.py::test_missing_robot_file_returns_empty_result PASSED [ 86%]
tests/unit/test_robot_parser.py::test_robot_binary_source_is_unsupported PASSED [ 87%]
tests/unit/test_robot_parser.py::test_robot_invalid_utf8_reports_safe_parse_error PASSED [ 88%]
tests/unit/test_robot_parser.py::test_robot_source_over_limit_reports_resource_error PASSED [ 89%]
tests/unit/test_robot_parser.py::test_robot_parser_rejects_non_path_input PASSED [ 90%]
tests/unit/test_scanner.py::test_scanner_includes_supported_metadata_files PASSED [ 91%]
tests/unit/test_scanner.py::test_scanner_rejects_oversized_configuration_file PASSED [ 92%]
tests/unit/test_scanner.py::test_scanner_rejects_binary_configuration_file PASSED [ 93%]
tests/unit/test_scanner.py::test_scanner_reports_inaccessible_subdirectory PASSED [ 94%]
tests/unit/test_workflow.py::test_workflow_sanitizes_dependencies_and_reports_present_config_files PASSED [ 95%]
tests/unit/test_workflow.py::test_workflow_requires_language_if_no_document_language_is_identified PASSED [ 96%]
tests/unit/test_workflow.py::test_workflow_persists_github_output_into_requested_workspace PASSED [ 97%]
tests/unit/test_writer.py::test_writer_overwrites_document_without_changing_sources PASSED [ 98%]
tests/unit/test_writer.py::test_writer_preserves_previous_document_after_replacement_failure PASSED [ 99%]
tests/unit/test_writer.py::test_writer_rejects_document_symlink PASSED   [100%]

============================ 102 passed in 21.88s =============================
```

Complete output is also saved in [`e2e-verification-pytest.txt`](./e2e-verification-pytest.txt).

Command: `uv build`

Build result:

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
- Working-tree scans currently include local environment/build/cache directories when present (for example `.venv`, `.pytest_cache`, and `dist`); these can add third-party symbols and make output vary by machine.
- The latest pytest run had no skipped tests; platform-created symlink traversal was not independently exercised.
- `uv build` succeeded, but emitted the README warning shown above because the repository has no root README file.

## Reviewer Checklist

- [ ] Correctness: requirements, supported edge cases, and failure behavior are covered.
- [ ] Secret redaction: `.env` values and credentials are excluded from generated docs, logs, and errors.
- [ ] IST timestamps: generated synchronization timestamps use the required IST format.
- [ ] `Project_DOCS.md`: verify root output, repeatability apart from timestamp, and documentation-only workflow commits.
