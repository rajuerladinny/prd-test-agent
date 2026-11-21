# Approved Cypress and Selenium batches

An approved run records its selected framework. Use PUT /api/orchestration/runs/{run_id}/{framework}/{scenario_id}/approval to save each scenario. The same ApprovalInput used by Playwright supports a final visible-text assertion, additional assertions and ordered click/reload/text interactions. Approving a different framework than the run's framework is rejected.

The separate runner credential can POST scenario_ids to /api/orchestration/runs/{run_id}/{framework}/approved-batch/{revision}. Framework is cypress or selenium, revision is the full Git commit SHA, and the batch contains 1–10 unique approved scenario IDs in execution order. Missing approvals and framework mismatches reject the complete batch.

Configure the approved-browser-execution environment's APPROVAL_API_ORIGIN and ORCHESTRATION_RUNNER_READ_TOKEN as for the Playwright runner, then manually dispatch Approved Cypress and Selenium execution at the approved revision. The runner reads the exact HTML blobs from that commit, generates tests through the existing adapters and starts a fresh browser for each scenario. Preview HTML must be trusted and self-contained. The preview response applies a Content Security Policy restricting external resources. GitHub runner network and sandbox isolation for arbitrary customer repositories are a further deployment requirement.

The workflow uploads results even when an assertion fails. Browser/setup failures produce blocked outcomes. A passing batch requires every approved scenario to pass.

After configuring the existing M8 producer pins for this workflow and revision, the human owner can POST scenario_ids, workflow_run_id and artifact_id to /api/orchestration/runs/{run_id}/{framework}/approved-batch/{revision}/report. The service reconstructs the owner's stored approvals, downloads the artifact and checks its digest and provenance. Only complete passed/failed results establish execution for this batch. Overall verified coverage remains zero.

The CI evidence fixture persists approvals in PostgreSQL for each framework. It runs cancellation and refresh, checks a fresh scenario starts Pending, and deliberately fails a third assertion. A separate job authenticates both GitHub artifacts and checks two passes and one failure per framework. These fixture producer pins must not be used for customer results.
