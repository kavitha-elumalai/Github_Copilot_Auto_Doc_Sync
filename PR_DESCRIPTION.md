## Summary

Adds reusable Agentic SDLC agents and prompts for requirements through release review. The orchestrator skill places PR creation in Phase 12, requires explicit approval before repository writes, and records the actual PR outcome in the Phase 13 report.

## Changes Made

- `.github/agents/architecture-agent.agent.md` — defines the architecture design role.
- `.github/agents/design-review-agent.agent.md` — defines the architecture risk-review role.
- `.github/agents/implementation-agent.agent.md` — defines the implementation workflow and checkpoints.
- `.github/agents/implementation-plan-agent.agent.md` — defines dependency-ordered planning.
- `.github/agents/qa-agent.agent.md` — defines unit, BDD, and E2E verification.
- `.github/agents/requirements-agent.agent.md` — defines requirements extraction and clarification.
- `.github/agents/review-agent.agent.md` — defines the seven-point review and PR-release workflow.
- `.github/agents/self-healing-agent.agent.md` — defines bounded automation reliability hardening.
- `.github/agents/state-management-agent.agent.md` — defines application state review.
- `.github/prompts/code-review.prompt.md` — standardizes the seven review dimensions.
- `.github/prompts/create-test-cases.prompt.md` — adds a reusable test-case generation prompt.
- `.github/prompts/generate-unit-tests.prompt.md` — adds a reusable unit-test generation prompt.
- `.github/prompts/raise-pr.prompt.md` — adds the Phase 12 PR preparation prompt.
- `.github/prompts/write-automation-script.prompt.md` — adds resilient automation authoring guidance.
- `.github/skills/sdlc-orchestrator/SKILL.md` — adds approval-gated PR creation before final reporting.
- `CHANGELOG.md` — records the new SDLC workflow resources.
- `PR_DESCRIPTION.md` — records this PR's scope, verification, limitations, and checklist.

## Test Evidence

- Runtime tests: Not run; this PR contains only Markdown workflow and prompt definitions.
- Static credential-pattern scan: no credential-like token matches in the selected agent, prompt, and skill files.
- The staged-scope and whitespace checks will be run before commit.

## Known Limitations

- The optional HITL tool hook and IDE MCP configuration are excluded; the hook requires separate security/runtime validation, and the MCP config contains environment-specific integration endpoints.
- Runtime behavior depends on the host's support for repository custom agents, prompt files, and skills.

## Reviewer Checklist

- [ ] Verify agent and prompt frontmatter is recognized by the intended VS Code/Copilot version.
- [ ] Confirm the orchestrator waits for approval before staging, committing, pushing, or creating a PR.
- [ ] Confirm Phase 13 reports a real PR URL or an explicit blocked status.
- [ ] Confirm excluded environment-specific configuration and hook code remain out of scope.
