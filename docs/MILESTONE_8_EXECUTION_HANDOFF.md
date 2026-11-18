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

## Candidate evidence validation

`POST /api/orchestration/execution/evidence/candidates/validate` validates the structure of *untrusted* candidate results, checks scenario and requirement identity, rejects duplicates and framework mismatches, and requires a 40-character revision SHA and numeric workflow run ID. Neither identifier is independently verified yet. Candidate pass/fail counts are **not** observed or certified results; `provenance_verified` remains false and verified coverage remains zero. A future ingestion endpoint must independently fetch and verify CI run provenance and artifacts before promoting evidence.

## GitHub Actions provenance matching (untrusted)

`POST /api/orchestration/execution/evidence/provenance/match` compares repository, workflow run ID, revision SHA, completed status, conclusion, event and artifact ID uniqueness between a caller-supplied receipt and candidate report. This **does not fetch GitHub** or authenticate the receipt. `metadata_matches=true` is not proof of execution; `provenance_verified=false` and verified coverage stays zero. Independent GitHub API retrieval, artifact integrity and revision checks are required before verified result ingestion.

## Independent GitHub run metadata fetch

`POST /api/orchestration/execution/evidence/github-run/inspect` uses a server-side `GITHUB_ACTIONS_READ_TOKEN` to query the fixed `api.github.com` workflow-run endpoint without redirects or environment proxies. It checks repository identity, immutable revision, run ID, and completed outcome against GitHub's response. This verifies only fetched run metadata, **not** test artifact contents or scenario results. Configure the token with least-privilege Actions read permission and keep it out of client requests. Future work must bind a specific allowed workflow, fetch and validate artifact content and evidence before reporting verified test results.

## GitHub artifact listing

`POST /api/orchestration/execution/evidence/github-run/artifacts/inspect` first verifies the workflow metadata through GitHub, then lists up to 100 artifacts for that run, rejecting mismatched run IDs, expired artifacts, duplicate IDs and oversized listings. This does **not** download, inspect or authenticate artifact contents; observed pass/fail results and verified coverage remain unavailable. The GitHub repo-name validator rejects dot segments before constructing a URL.

## Untrusted result artifact parser

`result_artifact_parser.parse_untrusted_results` accepts up to 1 MiB of JSON with a strict `results` array (maximum 5,000 entries). Each row requires `scenario_id`, `requirement_id` and a `passed|failed|skipped|blocked` status. It rejects duplicate scenarios, unknown requirement mappings, unexpected fields and oversized payloads. Candidate counts are **not** verified execution results. This parser is not wired to GitHub artifact downloads yet; a future step must retrieve bytes from GitHub and validate provenance and integrity.
