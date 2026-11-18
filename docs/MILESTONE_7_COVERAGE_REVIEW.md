# Milestone 7 — Coverage Review Agent

`POST /api/orchestration/coverage/review` inspects candidate scenario plans and human-supplied review metadata. It reports missing approvals and flags negative/edge-case candidates requiring explicit acceptance criteria.

This initial phase does **not** calculate observed coverage, execute tests, validate reviewer identities, or infer assertion quality from prose. `verified_coverage_pct` is always zero until an independently verified execution-evidence contract is implemented. Generated test previews do not yet carry scenario IDs, so attaching nonempty generated previews is rejected rather than guessing traceability.

Next: introduce explicit scenario IDs in generated artifacts, verify run-scoped reviewer provenance, and consume signed/validated execution results from an isolated runner. Do not merge until CI and review pass.
