# Milestone 5 — Review-gated Test Case Generation (foundation)

## API
`POST /api/orchestration/tests/generate` (existing orchestration bearer-token auth and feature flag).

Payload: `review` (the PRD analysis and explicit decisions for every requirement), `framework` (`playwright`, `cypress`, or `selenium`), and optional `suite_name`.

The endpoint rejects incomplete, rejected, or ambiguous requirements. Successful output contains one skipped test scaffold per approved requirement with a stable requirement ID and a target filename.

## Candidate repository evidence
The preview generation request optionally accepts a Milestone 4 `code_evidence` report. Every requirement ID, requirement text, source line, and evidence revision is validated before candidate source paths are attached to output test metadata. The files remain skipped scaffolds. This input is caller-provided, **not server-attested**; the new `POST /api/orchestration/runs/{run_id}/tests/generate-from-repository` endpoint independently fetches selected public GitHub source files at a pinned revision, and checks the repository against the run configuration when present. It still generates only skipped scaffolds.

## Safety and current limitations
- Generated files are intentionally **skipped and non-executable**. They contain TODOs, not invented selectors or assertions.
- The preview endpoint accepts review decisions supplied by the client and is **not** a persisted approval attestation. The new `POST /api/orchestration/runs/{run_id}/tests/generate` endpoint uses the owner-scoped checkpoint and stored review decisions, and rejects incomplete reviews. Generation now reads stored approvals under a PostgreSQL run-row lock, serializing against review writes that use the same lock. Checkpoint storage and run status are not yet a single cross-store transaction.
- No AI-assisted scenario generation, source-code-grounded selectors, framework-specific fixtures, actual test execution, or GitHub writeback is implemented yet.
- No coverage claim is made. Generated test files must undergo human review before activation.
- This is the first increment of Milestone 5, not the completed milestone.
