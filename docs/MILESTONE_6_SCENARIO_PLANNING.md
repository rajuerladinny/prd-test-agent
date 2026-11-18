# Milestone 6 — scenario planning foundation

The authenticated `POST /api/orchestration/scenarios/plan` endpoint produces **candidate** positive, negative, and edge-case scenarios for each explicitly approved, unambiguous PRD acceptance criterion. It can attach source-file paths from an optional Milestone 4 candidate traceability report, validating IDs, text, line numbers, and revisions.

## Trust and execution boundary

This endpoint is a **preview**: the caller supplies the review and optional source evidence. It is not persisted-run approval attestation. Scenario candidates intentionally have no invented test data, selectors, or assertions, are marked `review_required=true`, and `executable=false`. A negative or edge-case candidate does not imply the PRD defines that behavior. Execution, scenario approval persistence, and code generation are not implemented in this foundation.

## Next steps

Bind planning to owner-scoped persisted approvals, collect reviewer-verified input and assertion specifications, and implement isolated execution only after explicit approval and security review.

## Persisted-run planning and reviewed specifications

`POST /api/orchestration/runs/{run_id}/scenarios/plan` uses the owner-scoped checkpoint and stored decisions, locked against concurrent review writes. `POST /api/orchestration/scenarios/specifications/validate` checks explicit reviewer-supplied preconditions, inputs, expected outcomes, routes and selector notes against candidate identities. The specification validator is preview-only: its reviewer names and approvals are not independently authenticated or persisted. No executable test code is produced yet.

## Framework code preview

`POST /api/orchestration/scenarios/code/preview` accepts a complete set of caller-reviewed scenario specifications and a framework (`playwright`, `cypress`, or `selenium`). It returns inert, skipped test templates with reviewer notes encoded as string data. No runnable selectors, assertions, test execution, or repository writes are performed. This preview does not authenticate the named reviewer or persist scenario approvals; production use must bind the scenario plan and decisions to an owner-scoped run.

## Run-bound code preview

`POST /api/orchestration/runs/{run_id}/scenarios/code/preview` accepts framework and reviewer-supplied specifications but **not** an arbitrary client plan. It reconstructs the candidate plan from owner-scoped stored requirement decisions and rejects mismatched or incomplete specifications. Reviewer identity and scenario approvals are still caller-asserted and not persisted; templates remain skipped. This is not an execution endpoint.

## Execution-readiness audit

`POST /api/orchestration/scenarios/execution/readiness` rejects reports claiming executable tests, mismatched frameworks, duplicate filenames, or missing skip markers, and returns blockers with `ready=false`. This is **not** an executor, a parser or a sandbox; skip markers are not sufficient proof of safety. Running reviewed tests requires a separately designed isolated runner with explicit authorization, trusted dependencies, resource limits and auditable results.
