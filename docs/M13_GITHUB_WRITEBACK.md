# M13 approval-gated GitHub writeback

The last step of the agent's workflow: after requirements, scenarios and evidence are approved and verified, the team gets a **draft pull request** in its own repository with a requirement-to-evidence report. It needs its own approval, and nothing is ever merged automatically.

## What the pull request contains

Two files under `qa/prd-test-agent/<run-id>/`:

- `README.md`: the requirement review (ID, text, PRD line, decision), the approved scenarios (commit, preview file, steps, final assertion) and every verified evidence receipt (workflow run, artifact, integrity, execution, outcomes).
- `traceability.json`: the same data in a stable machine-readable form (`prd-test-agent/traceability@1`).

The files are built only from saved server-side state, never from what the browser sends. PRD text is escaped so it cannot add links, images or HTML to the report.

## The three steps

1. **Preview**: `GET /api/orchestration/runs/{run_id}/writeback/preview` returns the exact files, their SHA-256 digest and the branch name `prd-test-agent/<run>-<digest>`. Nothing changes.
2. **Approve**: `POST /api/orchestration/runs/{run_id}/writeback/approval` with `{"bundle_digest": "...", "base_branch": "main"}`. The server rebuilds the bundle and refuses if the digest no longer matches. The approval is stored per run and digest.
3. **Open**: `POST /api/orchestration/runs/{run_id}/writeback/pull-request` with `{"bundle_digest": "..."}`. The server rebuilds the bundle again, reserves the approval row so concurrent requests cannot open two pull requests, then:
   - checks the repository is on the allowlist and not archived;
   - reuses an existing pull request for the same branch if an earlier attempt already opened one;
   - creates one commit on a **new** branch from the base branch (an existing branch is reused only when it already holds exactly this bundle);
   - opens the pull request as a **draft**.

`GET /api/orchestration/runs/{run_id}/writeback` lists the approvals and pull requests for a run. In the saved workspace, the **Publish to GitHub** section does all three steps.

## Configure

1. Apply migration `005_writebacks.sql`: `python -m backend.setup_workspace` applies every migration.
2. Create a token for the target repositories only:
   - fine-grained personal access token or GitHub App installation token;
   - repository permissions: **Contents: Read and write**, **Pull requests: Read and write** (Metadata: Read is added automatically).
3. Set on the server, as secrets:
   - `WRITEBACK_GITHUB_TOKEN`: the token;
   - `WRITEBACK_REPOSITORIES`: comma-separated `owner/name` list. A run's repository must be on it.
4. Check `GET /ready`: `features.github_writeback` should be `true`.

## Guarantees and limits

- Only `api.github.com`, without redirects or environment proxies.
- No merge, approve, force-push, branch deletion or file writes outside `qa/prd-test-agent/`; the client has no code for any of them.
- A changed run (a new approval or evidence receipt) gives a new digest and needs a new approval.
- An attempt that fails is recorded with a short reason and can be retried; a stuck attempt can be retried after 10 minutes.
- GitHub errors are reported without response bodies or tokens.
- Draft pull requests in private repositories need a paid GitHub plan. On the free plan the request fails with an explanation and the branch is ready for you to open a pull request yourself.
- The approval identifies the single trusted team, not an individual reviewer. Per-user identity needs the planned OIDC sign-in.
