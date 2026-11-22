# PRD Test Agent

**▶ Live demo:** https://prd-test-agent-demo.onrender.com (public and read-only: a sample PRD, the review and approval flow, a recorded test report including a caught regression, and a guided tour. The free server may take about a minute to wake up.)

Requires Node 24, npm, and Python 3.12. From this folder:

    python -m pip install -r backend/requirements.txt
    npm install
    npx playwright install chromium
    npm start

Open http://127.0.0.1:4173 and choose **Load demo**. Review both scenarios, check each approval box and download the plan. Run it with:

    npm test -- examples/feature.md /path/to/plan.json

Running npm test alone uses the included reviewed demo plan. The runner starts the bundled order page unless TARGET_URL is set. Each scenario gets an isolated browser context. Results live under results/run-*/ with generated TypeScript specs, report.md, results.json, and screenshots when available. The CLI exits nonzero for any unresolved requirement, runner error or failed assertion.

## Try your own requirements
Save a Markdown PRD with unique single-line bullets under a “## Acceptance criteria” heading. Upload this file and supply feature paths and data-testid values. Draft plan creates one editable scenario per bullet. Without model credentials the step lists start empty. For assisted drafting, set OPENAI_API_KEY and OPENAI_MODEL in the server environment before starting. Clicking Draft plan then sends the acceptance criteria and supplied UI context to OpenAI. Verify the proposed steps before approving.

The editor accepts JSON step arrays, for example:
```json
[["open","/orders/123"],["click","cancel"],["reload"],["text","status","Cancelled"]]
```
Supported actions are open, click, reload, exact visible text assertion, and hidden assertion. Locators use data-testid. Set TARGET_URL to a running feature preview you control. The preview must supply repeatable test data. The review server is local and intended for one reviewer.

## Verify the demo
Run node --test scripts/core.test.mjs for the unit checks. For the browser regression exercise, remove the sessionStorage.setItem line in demo/index.html and run npm test. AC-1 should fail after refresh and AC-2 should pass. Restore the line and rerun. CHROMIUM_PATH can optionally point to an existing Chromium executable.

## GitHub Actions
The included pull_request workflow runs the bundled example against the checked-out merge candidate and uploads evidence. To use your own project, update the workflow's npm test arguments to point to your committed PRD and reviewed plan, start your app or set TARGET_URL to a preview of the same revision. Add playwright as a required status check in the target branch rules if it should gate merging. GitHub App installation, chat, PR writeback, approvals and merge automation are future work.

## Choose a test framework

Choose Playwright, Cypress, or Selenium in the review screen. The downloaded plan saves that selection, and npm test uses it for each approved criterion. Existing plans default to Playwright. To run the same plan on a different engine, set TEST_FRAMEWORK to playwright, cypress, or selenium.

For Cypress, install its browser bundle with npx cypress install if needed. Selenium uses Chrome and a matching driver (on PATH or resolved by Selenium Manager). Playwright uses its installed Chromium. All three write generated TypeScript, JSON results and a Markdown report in the run directory. Each CI matrix job tests the deliberately broken demo and the restored feature, then uploads its own evidence.

## Pilot on a team pull request

The repository root is a GitHub composite action. A team can check out its application, start the feature from that revision (or deploy it to a revision-specific preview), then invoke the action. The runner uses the framework saved in the reviewed plan. The job fails for a failed assertion, an unresolved requirement, a runner error, or invalid inputs. A completed run publishes a requirement status table to the job summary and uploads evidence even when a test fails.

A workflow step for a separate consumer repository looks like this. Replace AGENT_COMMIT_SHA with a reviewed full commit SHA from this repository. Use an Ubuntu 24.04 runner and set job permissions to contents: read. Place this step after checkout and preview startup.

```yaml
- uses: rajuerladinny/prd-test-agent@AGENT_COMMIT_SHA
  with:
    prd: qa/feature.md
    plan: qa/plan.json
    preview-url: ${{ steps.preview.outputs.url }}
```

The private agent repository must be available to the calling repository under GitHub Actions access settings. The pilot assumes an unauthenticated feature preview reachable by the runner and, for Selenium, Chrome and a compatible driver. The preview provider must bind the URL to the tested revision. The included Pilot integration workflow demonstrates this by serving the checked-out demo locally. Teams can require their pilot job in branch rules.

For a three-PR pilot, record test authoring minutes, edits to generated steps, defects caught, and final reviewer sign-off per PR. Use the normal review and merge controls in the pilot repository.

The review UI uses React 19, strict TypeScript, and Vite. Run npm start to build and serve it with the local drafting API. Run npm run build:ui for the standalone type check and production build.

## Backend and deployment

FastAPI serves the React build, the drafting endpoint, and GET /health. Python owns the review API. The Playwright, Cypress and Selenium runners remain in Node for GitHub Actions. Use a Python virtual environment for the server. Run python -m unittest backend.test_app to verify the API independently.

To build the deployable review service, run docker build -t prd-review . and docker run --rm -p 127.0.0.1:4173:4173 prd-review. Set REVIEW_ORIGIN to the exact browser origin when using a different address. Supply optional model credentials only to the runtime. This deployment is for a single trusted team behind access control. Tenant accounts and user-specific GitHub App authentication are pending.


## Multi-agent orchestration roadmap

The current application already supports PRD-based drafting, human review, Playwright/Cypress/Selenium execution and GitHub Actions integration. **Multi-agent orchestration is a planned extension, not an already-running feature.**

### How the proposed end-to-end workflow works

1. **User input:** Upload a PRD, authorize a GitHub repository at a pinned revision, and select Playwright, Cypress or Selenium.
2. **PRD Analysis Agent:** Extract requirement IDs, expected behavior, test scenarios and missing details.
3. **Code Analysis Agent:** Read authorized application code, existing tests, routes and selectors to ground generated tests.
4. **Test Generation Agent:** Produce framework-specific tests using reusable adapters.
5. **Coverage Review Agent:** Verify traceability and assertions; request bounded corrections for invalid scripts.
6. **Human approval:** Pause before running generated tests.
7. **Execution service:** Run approved tests in an isolated environment; capture pass/fail/blocked status, screenshots, traces and logs.
8. **Reporting service:** Generate a requirement-to-test coverage report and downloadable evidence.
9. **GitHub writeback:** After a **separate approval**, create a branch and draft pull request. Never auto-merge.

The **orchestrator** acts like a project manager: it routes tasks, maintains state, handles errors and retries, and resumes paused workflows. We plan to implement it ourselves using **LangGraph in the Python/FastAPI backend**, with **Pydantic** contracts and **PostgreSQL** checkpoints. React + TypeScript remains the frontend. Test runners and reporting remain deterministic services rather than autonomous agents.

For the detailed architecture diagram, security boundaries, failure handling and step-by-step milestones, read [Multi-Agent Orchestration Architecture](docs/MULTI_AGENT_ORCHESTRATION.md).

**Implementation sequence:** repository audit and documentation → orchestration foundation → PRD analysis → GitHub code analysis → test generation → review and approvals → isolated execution → reporting and draft PRs → production hardening. Each milestone must pass checks and review before merge.
