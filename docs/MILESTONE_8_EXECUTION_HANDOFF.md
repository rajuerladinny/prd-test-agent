# Milestone 8 — Execution handoff and reporting integration

Initial endpoint: `POST /api/orchestration/execution/handoff/preview`.

The response combines scenario-linked skipped scaffold metadata, requirement/scenario review gaps, and execution readiness blockers. It never executes tests, writes to repositories, or grants runner authorization. This is a handoff contract, not integration with the existing deterministic pilot runner yet.

Next: bind handoff to owner-scoped persisted run and independently authenticated scenario reviews; implement a restricted runner adapter, provenance-aware result ingestion, and reporting without accepting untrusted client execution claims. CI must pass before merging.
