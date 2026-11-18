# Milestone 8 — Execution handoff and reporting integration

Initial endpoint: `POST /api/orchestration/execution/handoff/preview`.

The response combines scenario-linked skipped scaffold metadata, requirement/scenario review gaps, and execution readiness blockers. It never executes tests, writes to repositories, or grants runner authorization. This is a handoff contract, not integration with the existing deterministic pilot runner yet.

Next: bind handoff to owner-scoped persisted run and independently authenticated scenario reviews; implement a restricted runner adapter, provenance-aware result ingestion, and reporting without accepting untrusted client execution claims. CI must pass before merging.

## Run-bound handoff

`POST /api/orchestration/runs/{run_id}/execution/handoff/preview` accepts a framework and reviewer-supplied scenario specifications. It reconstructs the scenario plan from persisted requirement approvals and generates skipped artifacts server-side. Client-supplied plans or code are not accepted by this endpoint. Reviewer identity is still not authenticated independently; no runner is invoked.

## Runner adapter and reporting preview

`POST /api/orchestration/execution/handoff/inspect` checks framework and scenario identity but always refuses dispatch of skipped multi-agent scaffolds. `POST /api/orchestration/execution/handoff/report/preview` returns unexecuted metadata with zero pass/fail and verified coverage. Both are preview-only and accept caller-supplied metadata; they are not evidence ingestion endpoints. The pre-existing pilot runner continues to operate independently on human-reviewed step plans. Next work: authenticated review attestations, conversion to validated step plans, revision-pinned isolated runner dispatch, signed results and evidence-backed reports.

## Preferred run-bound reporting endpoints

Use `POST /api/orchestration/runs/{run_id}/execution/handoff/inspect` and `POST /api/orchestration/runs/{run_id}/execution/handoff/report/preview` for owner-scoped previews. Both reconstruct the plan from persisted requirement approvals and regenerate skipped code on the server. The earlier non-run endpoints accept caller-provided preview metadata and must not be treated as trusted attestations. No endpoint in this milestone grants execution authorization or verifies pass/fail.
