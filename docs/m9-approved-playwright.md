# Execute an approved Playwright scenario

M9 supports a single generated assertion against visible text on a data-testid in a self-contained HTML preview. The worker serves the HTML blob directly from the approved Git commit. It supports inline application logic. Separate assets and authenticated or remote previews require another runner integration.

1. Apply migrations 001, 002 and 003 to the orchestration database. Start a Playwright run with repository set to owner/name, approve its requirements, then approve the run. Use the run's scenario plan to select a scenario ID.
2. With the existing owner bearer credential, PUT /api/orchestration/runs/{run_id}/playwright/{scenario_id}/approval with revision (40-character commit SHA), preview_file (repository-relative HTML), test_id and expected_text. The server derives the scenario's requirement and objective. PostgreSQL binds the approval to the owner, run, scenario, repository, revision and assertion. Retrying identical content is safe. Changed assertions require a new approval on a new run or revision.
3. Deploy the approval API over HTTPS. Set a distinct ORCHESTRATION_RUNNER_READ_TOKEN on the server. Configure the approved-playwright GitHub environment with the same read-only secret and the APPROVAL_API_ORIGIN variable. Restrict that environment to reviewed refs. The single-team credential identifies the team, not an individual reviewer.
4. Dispatch Approved Playwright execution in the same repository on a reviewed ref pointing at the approved commit. Pass the run UUID and scenario ID. The runner fetches the stored contract, checks repository and SHA, generates a Playwright test and uploads a single M8-format results.json. Assertion failures fail the job; setup failures cannot yield a passing result.
5. Set the M8 evidence producer pins to this reviewed repository, workflow ID and revision. POST workflow_run_id, artifact_id and framework=playwright to /api/orchestration/runs/{run_id}/playwright/{scenario_id}/approved/{revision}/report. Only a digest-verified artifact from the pinned workflow whose name binds the complete stored approval can confirm this scenario's execution. Overall verified coverage remains zero; the single result does not cover other scenarios.

CI exercises the same persistence, generation, browser execution and independent artifact download using an ephemeral database and a demo order. The fixture workflow must never be configured as the production producer.

## Multi-step approvals (M10)

The same approval endpoint accepts an optional ordered interactions array. It supports up to 16 click, reload, or text steps before the required final text assertion. An omitted or empty array preserves the original single-assertion approval and artifact identity. For example, approve this sequence to check cancellation survives refresh:

```json
{
  "revision": "0123456789abcdef0123456789abcdef01234567",
  "preview_file": "demo/index.html",
  "interactions": [
    {"action":"text","test_id":"status","expected_text":"Pending"},
    {"action":"click","test_id":"cancel"},
    {"action":"reload"}
  ],
  "test_id":"status",
  "expected_text":"Cancelled"
}
```

The full step sequence participates in the approval identity. Changing or reordering steps on an existing run/scenario/revision produces a conflict. Each scenario still produces one M8 outcome, regardless of how many intermediate assertions it contains. CI checks both a successful sequence and a deliberately mismatched final assertion using separately approved scenarios.
