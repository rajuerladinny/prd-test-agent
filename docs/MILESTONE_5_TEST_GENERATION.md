# Milestone 5 — Review-gated Test Case Generation (foundation)

## API
`POST /api/orchestration/tests/generate` (existing orchestration bearer-token auth and feature flag).

Payload: `review` (the PRD analysis and explicit decisions for every requirement), `framework` (`playwright`, `cypress`, or `selenium`), and optional `suite_name`.

The endpoint rejects incomplete, rejected, or ambiguous requirements. Successful output contains one skipped test scaffold per approved requirement with a stable requirement ID and a target filename.

## Safety and current limitations
- Generated files are intentionally **skipped and non-executable**. They contain TODOs, not invented selectors or assertions.
- The preview endpoint accepts review decisions supplied by the client and is **not** a persisted approval attestation. The new `POST /api/orchestration/runs/{run_id}/tests/generate` endpoint uses the owner-scoped checkpoint and stored review decisions, and rejects incomplete reviews. Production hardening still needs an atomic snapshot/transaction to avoid concurrent approval changes.
- No AI-assisted scenario generation, source-code-grounded selectors, framework-specific fixtures, actual test execution, or GitHub writeback is implemented yet.
- No coverage claim is made. Generated test files must undergo human review before activation.
- This is the first increment of Milestone 5, not the completed milestone.
