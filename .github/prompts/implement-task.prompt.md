---
mode: 'agent'
description: 'Implement a specific task from impl-plan.md following project architecture and security rules'
---
Read `#file:.github/copilot-instructions.md`, `#file:architecture.md`, and `#file:impl-plan.md`.
Implement ONLY the requested task(s) from `impl-plan.md`:
1. Write clean, typed Python 3.11+ code matching the architecture.
2. Enforce `SecretRedactor` fail-closed rules and `"Not Found"` fallbacks.
3. Create corresponding unit tests in `tests/` for the implemented component.
4. Run `pytest` in the terminal to verify before finishing.
