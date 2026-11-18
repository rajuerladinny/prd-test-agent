# Milestone 7 — Coverage Review Agent

`POST /api/orchestration/coverage/review` inspects candidate scenario plans and human-supplied review metadata. It reports missing approvals and flags negative/edge-case candidates requiring explicit acceptance criteria.

This initial phase does **not** calculate observed coverage, execute tests, validate reviewer identities, or infer assertion quality from prose. `verified_coverage_pct` is always zero until an independently verified execution-evidence contract is implemented. Reviewed generated test previews now carry explicit scenario IDs. Legacy generated tests without scenario IDs cannot be counted as scenario-linked scaffolds. Traceability validates requirement/scenario consistency and rejects duplicates; scaffolds are never counted as verified execution coverage.

Next: introduce explicit scenario IDs in generated artifacts, verify run-scoped reviewer provenance, and consume signed/validated execution results from an isolated runner. Do not merge until CI and review pass.

## Owner-scoped review endpoint

`POST /api/orchestration/runs/{run_id}/coverage/review` reconstructs the scenario plan from the run's persisted requirement approvals, scoped to the authenticated owner. It accepts only scenario specification metadata, not an arbitrary plan. Missing scenario approvals are reported as gaps; caller-supplied reviewer identities are not yet independently verified or stored. This endpoint does not execute tests or assert verified coverage.

## Scenario-level scaffold evidence

`GeneratedTest.scenario_id` is optional for backward compatibility. Reviewed code previews set it explicitly. The coverage review accepts generated previews only when each artifact has a known scenario ID, matching requirement ID and unique filename. It reports scaffold counts independently from review counts and verified execution coverage (which remains zero). No skipped template is proof of a successful test.
