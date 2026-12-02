---
mode: 'agent'
description: 'Run structured 7-point capstone peer code review'
---
Act as a Senior Peer Code Reviewer. Audit the entire `src/` and `tests/` directories against `#file:requirements.md` and `#file:architecture.md`.
Evaluate every area in this checklist and produce a structured markdown report in `code-review-report.md`:
1. **Correctness:** Does each component behave as specified in `requirements.md` (including IST timestamps and `PROJECT_DOCS.md` output)?
2. **Security:** Are secrets excluded from output, logs, and errors? Is user input validated?
3. **Error Handling:** Are all API failures, missing files, binary files, and empty repos handled gracefully with exact errors?
4. **Test Coverage:** Do tests cover happy paths AND `"Not Found"` / missing-field edge cases?
5. **Code Clarity:** Are function names self-explanatory and easy to follow without excessive comments?
6. **DRY Principle:** Is there duplicated logic that should be refactored into a shared helper?
7. **Dependency Safety:** Check `pyproject.toml` / `uv.lock` for any known-vulnerable or unpinned package versions.
