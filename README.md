# PRD Test Agent: prove that every requirement was tested

![README hits](https://hitscounter.dev/api/hit?url=https%3A%2F%2Fgithub.com%2Frajuerladinny%2Fprd-test-agent&label=README%20Hits&icon=github&color=%230a58ca)

[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![PRD feature tests](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/feature-tests.yml/badge.svg)](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/feature-tests.yml)
[![Orchestration checks](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/orchestration.yml/badge.svg)](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/orchestration.yml)
[![Connected workspace](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/workspace-checks.yml/badge.svg)](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/workspace-checks.yml)
![React 19](https://img.shields.io/badge/React-19-149eca?logo=react&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?logo=fastapi&logoColor=white)
![Playwright, Cypress and Selenium](https://img.shields.io/badge/tests-Playwright%20%7C%20Cypress%20%7C%20Selenium-2ea44f)
[![Live demo](https://img.shields.io/badge/%E2%96%B6%20live%20demo-try%20it%20now-2ea44f.svg)](https://prd-test-agent-demo.onrender.com)

PRD Test Agent turns a product requirements document (PRD) into browser tests that **a person approves**. It then shows which requirements work, which are broken and which nobody has checked.

![Overview: plant a bug in an insurance quote page and watch the test catch it](docs/images/overview.png)

> **Status:** v0.4, a working service for one trusted team. Use made-up data in tests. Per-user sign-in is not built yet; see [Limitations](#limitations).

**What it does:** Reads the acceptance criteria in your PRD, helps draft the test steps, waits for your approval, runs the tests in Playwright, Cypress or Selenium, and reports a result for every requirement.

**Who it is for:** Teams that have to prove what was tested, for example in insurance, banking, or client work with a sign-off.

**Technology:** React 19, TypeScript, Python, FastAPI, LangGraph, PostgreSQL (saved workspace only), Playwright, Cypress, Selenium and GitHub Actions. AI drafting is optional.

**Get involved:** See [CONTRIBUTING.md](CONTRIBUTING.md) and the [security guidelines](SECURITY.md). Never add real customer data. The project uses the Apache License 2.0; see [LICENSE](LICENSE).

**Suggested GitHub topics:** `test-automation`, `playwright`, `cypress`, `selenium`, `qa`, `requirements-traceability`, `github-actions`, `ai-agents`, `fastapi`, `react`.

**▶ [Try the live demo](https://prd-test-agent-demo.onrender.com)** (sample data, nothing saved; the free server may take about a minute to wake up). Or run it yourself: `docker build -t prd-review . && docker run --rm -p 127.0.0.1:4173:4173 prd-review` and open http://127.0.0.1:4173.

## Contents

- [Why not just ask an AI agent?](#why-not-just-ask-an-ai-agent)
- [How it works](#how-it-works)
- [See it catch a bug](#see-it-catch-a-bug)
- [Draft a plan from your page](#draft-a-plan-from-your-page)
- [Use it on your pull requests](#use-it-on-your-pull-requests)
- [Features](#features)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Deploy](#deploy)
- [API](#api)
- [Security model](#security-model)
- [Development and CI](#development-and-ci)
- [Roadmap](#roadmap)
- [Limitations](#limitations)
- [Contributing](#contributing)

## Why not just ask an AI agent?

You can, and for a quick check you should. Use PRD Test Agent when someone will ask you to **prove** what was tested.

| The question | AI agent on its own | PRD Test Agent |
|---|---|---|
| Which requirements were tested? | You read the test code to work it out. | Every requirement is listed with its own result. |
| Who agreed that the test is right? | It depends on who reviewed the code. | A person approves the exact steps before they can run. |
| What if the test is wrong? | The agent may change a failing test until it passes. | Tests come only from the approved plan. The agent cannot approve its own changes. |
| What if the PRD changes? | Old tests keep passing without a warning. | The run stops until someone reviews the new wording. |
| What can you show a client or auditor? | Test code and a chat history. | A report that links each requirement to its evidence. |

They work well together: let your coding agent build the feature, and use this to check it against the PRD.

## How it works

```mermaid
flowchart TB
    A["You: add the PRD<br/>each bullet is one requirement"] --> B["Agent: draft the test steps<br/>optional AI help"]
    B --> C{"You: do these steps<br/>prove the requirement?"}
    C -- "Edit" --> B
    C -- "Approve" --> D["GitHub: run approved tests<br/>on every pull request"]
    D --> E["You: read the report<br/>passed, failed or needs review"]
```

![Review: read each test as plain sentences, then approve it](docs/images/review.png)

| Part | What it does |
|---|---|
| Overview page | Explains the flow and replays recorded runs with planted bugs. |
| Design tests | Add requirements, read each test in plain sentences, approve it and export it. |
| Draft command | Reads your PRD and page, and drafts an unapproved plan with your own AI key. Needs no server or database. |
| Runner and GitHub Action | Runs the approved plan and writes the report. Needs no server or database. |
| Saved workspace (optional) | Stores reviews and approvals, verifies GitHub evidence and opens draft pull requests. Needs PostgreSQL. |

### The saved workspace

For teams that want history and stronger proof. Each approval is tied to an exact commit, and results count only after the server checks them with GitHub.

```mermaid
flowchart TB
    A["Review every requirement"] --> B["Plan positive, negative<br/>and edge-case tests"]
    B --> C{"Approve steps, expected text<br/>and exact commit"}
    C --> D["GitHub Actions runs them<br/>in a fresh browser"]
    D --> E["Server checks the evidence<br/>digest, workflow, revision"]
    E --> F{"Approve the exact<br/>files to publish"}
    F --> G["Draft pull request<br/>never merged automatically"]
```

Not every step uses AI. Drafting can; running, checking and reporting are ordinary code. The full design is in [docs/MULTI_AGENT_ORCHESTRATION.md](docs/MULTI_AGENT_ORCHESTRATION.md).

### Key safeguards

- Nothing runs until a person approves its steps. Editing a step clears the approval.
- If the PRD and the approved plan no longer match, the run stops.
- An unapproved requirement is reported as "Needs review", never as passed.
- PRD text is treated as data, so it cannot turn into code.
- The app only opens draft pull requests. It cannot merge them.

## See it catch a bug

[`demo/quote.html`](demo/quote.html) is a made-up home insurance quote page with [11 requirements](examples/home-insurance.md). CI plants five bugs in it, one at a time, and checks that the right requirement fails each time:

| Planted bug | Caught by |
|---|---|
| Any text is accepted as a postcode | AC-2 |
| The £500 excess discount was dropped | AC-5 |
| Customers with 3 or more claims get a price | AC-7 |
| Homes over £1,000,000 are priced online | AC-8 |
| Refreshing the page loses the quote | AC-11 |

```bash
npm test -- examples/home-insurance.md examples/home-insurance-plan.json   # all 11 pass
node --test scripts/quote-demo.test.mjs                                    # all 5 bugs are caught
```

We chose these bugs to show how the report works. They are not a measure of how many bugs it finds in other products.

## Draft a plan from your page

```bash
npm install && npx playwright install chromium
export ANTHROPIC_API_KEY=...     # or OPENAI_API_KEY
npm run draft -- qa/feature.md https://preview.example.com/quote --max-cost 0.50
```

It reads the page's fields, buttons and test IDs, and writes `plan.json` with every test marked `"approved": false`. Nothing runs until you approve it. When the page cannot prove a requirement, its steps stay empty and a note says why. Add `--dry-run` to see exactly what would be sent to the AI, without a key. Details and limits are in the [guide](docs/GUIDE.md#draft-a-plan-from-a-page).

## Use it on your pull requests

Commit your PRD and the approved plan to your repository, then add this workflow:

```yaml
name: PRD checks
on: pull_request
permissions:
  contents: read
jobs:
  prd:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      # Start your app here, or point preview-url at a preview of this revision.
      - uses: rajuerladinny/prd-test-agent@COMMIT_SHA   # use a full commit SHA that you have reviewed
        with:
          prd: qa/feature.md
          plan: qa/plan.json
          preview-url: http://127.0.0.1:3000
```

The job fails if a requirement fails or still needs review. The report and screenshots are attached to the run. More detail is in the [guide](docs/GUIDE.md#pilot-on-a-team-pull-request).

## Features

### Design tests (no database needed)

- Upload a Markdown PRD and get one test per acceptance criterion.
- Steps: open a page, click, fill in a field, choose an option, tick a box or radio, refresh, check text, and check that something is hidden.
- Read each test as plain sentences, or edit it visually or as JSON.
- Optional AI drafting with your own OpenAI key. Without one, you add the steps.
- Download the approved plan, or ready-made Playwright, Cypress or Selenium files placed where your repository keeps its tests.

### Saved workspace (PostgreSQL)

- Requirement IDs, with vague words such as "fast" flagged as questions.
- Positive, negative and edge-case suggestions for each approved requirement.
- Approvals saved permanently and tied to a commit.
- Evidence checked with GitHub before it counts.
- **Connect GitHub:** install the GitHub App on the repositories you choose, and approved tests arrive as a draft pull request. See [docs/M17_CONNECT_GITHUB.md](docs/M17_CONNECT_GITHUB.md).

## Quick start

Requires Node.js 24, npm and Python 3.12.

```bash
git clone https://github.com/rajuerladinny/prd-test-agent.git
cd prd-test-agent
python -m pip install -r backend/requirements.txt
npm install
npx playwright install chromium
npm start
```

Open http://127.0.0.1:4173 and choose **Try it with a sample PRD**. Approve all 11 tests and download the plan. Then run it:

```bash
npm test -- examples/home-insurance.md /path/to/plan.json
```

`npm test` on its own runs the included reviewed demo plan against the bundled order page. Results land in `results/run-*/`.

### Run with Docker

```bash
docker build -t prd-review .
docker run --rm -p 127.0.0.1:4173:4173 prd-review
```

The image runs as an unprivileged user, has a health check, and serves the React build and the API together.

### Turn on the saved workspace

```bash
export ENABLE_ORCHESTRATION=true
export ORCHESTRATION_DATABASE_URL=postgresql://user:pass@localhost:5432/prd_agent
export ORCHESTRATION_API_TOKEN=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
python -m backend.setup_workspace     # applies all migrations and LangGraph checkpoint tables
npm start
```

For the browser workspace, also set `PRIVATE_DEMO_AUTH=true`, `DEMO_USERNAME`, `DEMO_PASSWORD` and `REVIEW_ORIGIN`. Step-by-step instructions for every feature are in [docs/GUIDE.md](docs/GUIDE.md).

## Configuration

Settings are environment variables. At startup the server logs a warning for anything missing or unsafe, and `GET /ready` lists the same problems without revealing any secret.

| Variable | Needed for | What it does |
|---|---|---|
| `REVIEW_ORIGIN` | All browser changes | The exact origin of the page, e.g. `https://your-app.onrender.com`. Requests from other origins are refused. |
| `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | `npm run draft` | The key for the AI provider you choose. Read from the environment only; never saved or logged. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | AI-assisted drafting in the review page | Optional. Without them, steps start empty for you to write. |
| `PRIVATE_DEMO_AUTH`, `DEMO_USERNAME`, `DEMO_PASSWORD` | Private deployment | HTTP Basic sign-in in front of everything except `/health`. Use a long random password. |
| `ENABLE_ORCHESTRATION` | Saved workspace | Turns on the LangGraph workflow and its API. Off by default. |
| `ORCHESTRATION_DATABASE_URL` | Saved workspace | PostgreSQL connection string. Run `python -m backend.setup_workspace` once. |
| `ORCHESTRATION_API_TOKEN` | API access without the browser | Owner bearer token, 32+ characters. |
| `ORCHESTRATION_RUNNER_READ_TOKEN` | GitHub Actions runner | Separate read-only token for exporting approved scenarios. Must differ from the owner token. |
| `EVIDENCE_REPOSITORY`, `EVIDENCE_WORKFLOW_ID`, `EVIDENCE_REVISION_SHA`, `GITHUB_ACTIONS_READ_TOKEN` | Evidence verification | Pin the trusted producer workflow and read its artifacts. See [docs/m8-verified-artifacts.md](docs/m8-verified-artifacts.md). |
| `ENABLE_GITHUB_APP`, `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_HOMEPAGE` | Connect GitHub | Teams install the GitHub App on the repositories they choose; approved tests open as a draft pull request there. See [docs/M17_CONNECT_GITHUB.md](docs/M17_CONNECT_GITHUB.md). |
| `WRITEBACK_GITHUB_TOKEN`, `WRITEBACK_REPOSITORIES` | Draft pull requests without the app | A token with Contents and Pull requests write access, and a comma-separated allowlist of `owner/name` repositories. |
| `TARGET_URL`, `TEST_FRAMEWORK`, `CHROMIUM_PATH` | CLI runner | Feature preview to test, framework override, and an optional Chromium path. |
| `LOG_LEVEL` | Logging | `INFO` by default. Logs never contain request bodies, query strings or credentials. |

## Deploy

| Option | What you get | Guide |
|---|---|---|
| **Render (private demo)** | The review app behind HTTP Basic sign-in, from [`render.yaml`](render.yaml) | [docs/PRIVATE_RENDER_DEMO.md](docs/PRIVATE_RENDER_DEMO.md) |
| **Render + PostgreSQL** | The full saved workspace, evidence verification and writeback | [docs/M12_PRIVATE_WORKSPACE.md](docs/M12_PRIVATE_WORKSPACE.md), [docs/M13_GITHUB_WRITEBACK.md](docs/M13_GITHUB_WRITEBACK.md) |
| **GitHub Action in your repository** | Reviewed plans run against each pull request's preview | [docs/GUIDE.md](docs/GUIDE.md#pilot-on-a-team-pull-request) |
| **Any Docker host** | The app on your own infrastructure | `docker run -p 4173:4173 prd-review` behind HTTPS |

**Production checklist:** HTTPS only; `REVIEW_ORIGIN` set to the exact origin; long random passwords and tokens kept in the host's secret settings; the runner token different from the owner token; a writeback allowlist with only the repositories you intend; `/health` for liveness and `/ready` for configuration and database checks.

## API

Interactive docs are served at `/docs`. The main groups:

| Group | Examples |
|---|---|
| Service | `GET /health`, `GET /ready`, `POST /draft` |
| Runs | `POST /api/orchestration/runs`, `GET /api/orchestration/runs/{id}`, `POST /api/orchestration/runs/{id}/approval` |
| Requirement review | `GET` and `PUT /api/orchestration/runs/{id}/requirements/review` |
| Scenarios | `POST /api/orchestration/runs/{id}/scenarios/plan`, `PUT /api/orchestration/runs/{id}/{framework}/{scenario}/approval` |
| Runner exports (runner token) | `GET /api/orchestration/runs/{id}/playwright/{scenario}/approved/{sha}`, `POST .../{framework}/approved-batch/{sha}` |
| Evidence | `POST /api/workspace/runs/{id}/scenarios/{scenario}/approved/{sha}/report`, `GET /api/workspace/runs/{id}/reports` |
| Writeback | `GET /api/orchestration/runs/{id}/writeback/preview`, `POST .../writeback/approval`, `POST .../writeback/pull-request` |

## Security model

- **Human approval at every gate**: requirements, scenarios, and writeback are approved separately. Approvals bind exact content (commit SHA, assertions, bundle digest), so changed content needs a new approval.
- **Separate identities**: the browser owner, the API owner token and the read-only runner token are different credentials; the runner cannot read or change the workspace.
- **Evidence is verified, not trusted**: the server downloads artifacts from GitHub itself and checks digest, workflow, revision and scenario identity. Overall verified coverage stays at zero until evidence proves otherwise.
- **Least-privilege writeback**: allowlisted repositories only, new branches only, files only under `qa/prd-test-agent/`, draft pull requests only, and no merge, approve, force-push or delete operation in the code.
- **Untrusted input handled as data**: PRD text is escaped before it reaches a report or pull request; repository content is never executed during analysis.
- **Browser protections**: same-origin checks on every change, a strict Content Security Policy, `nosniff`, no framing, no referrer, `no-store` caching for private responses, and HSTS behind HTTPS.
- **Secrets stay on the server**: logs and `/ready` report problems without values; GitHub tokens never reach the browser.

The full guidelines, including how to run the Action safely and what data to keep out, are in [SECURITY.md](SECURITY.md).

## Development and CI

```bash
python -m unittest backend.test_app backend.test_hardening backend.test_writeback   # fast backend checks
node --test scripts/core.test.mjs                                                   # runner unit checks
node --test scripts/draft.test.mjs scripts/draft-page.test.mjs                      # draft command, with made-up AI replies
node --test scripts/quote-demo.test.mjs                                             # planted insurance bugs
npm run build:ui                                                                    # strict TypeScript + Vite build
```

The full backend suite runs against a real PostgreSQL service in CI. Every pull request runs:

| Workflow | What it proves |
|---|---|
| PRD feature tests | Both sample plans pass in Playwright, Cypress and Selenium, and planted bugs are caught |
| Orchestration checks | The whole backend suite, including PostgreSQL integration, hardening and writeback |
| Connected workspace | The real browser UI saves an approval, runs its test and verifies the artifact end to end |
| Review service | The Docker image builds and its tests pass inside it |
| Pilot integration | The composite GitHub Action works from a consumer repository's point of view |
| Evidence and runner checks | Artifact verification and approved-batch execution contracts |

Dependabot proposes dependency updates monthly. The code layout is described in [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md).

## Roadmap

- [x] Reviewed requirements to Playwright tests, then Cypress and Selenium
- [x] React 19 review workspace and FastAPI backend
- [x] LangGraph orchestration with PostgreSQL checkpoints and idempotent runs
- [x] PRD analysis, persisted requirement review and scenario planning
- [x] Pinned GitHub code inspection and candidate traceability
- [x] Approved, revision-bound execution in three frameworks with verified artifacts
- [x] Connected private workspace from PRD to saved verified results
- [x] Approval-gated draft pull request writeback; production hardening
- [x] Form steps and a home insurance example with planted bugs
- [x] Overview page that explains the purpose, and tests shown as plain sentences
- [x] Draft a plan from the page itself, with a choice of AI provider and a spending limit
- [ ] Find elements by label or role, not only `data-testid`
- [ ] Trigger approved GitHub Actions runs from the workspace instead of by hand
- [x] Connect GitHub: GitHub App installation with verified ownership and per-repository tokens; approved tests added to the repository as a draft pull request
- [ ] Per-user sign-in (OIDC)
- [ ] Sandboxed runners for arbitrary customer previews
- [ ] LLM-assisted requirement extraction with cited evidence
- [ ] Metrics and tracing (OpenTelemetry), load tests

## Limitations

- One trusted team per deployment. The browser sign-in is HTTP Basic, not per-user accounts.
- Tests find elements by `data-testid`. An app without these attributes needs them added.
- "Check hidden" also passes when an element does not exist, so pair it with a text check.
- The saved workspace supports click, reload and visible-text checks on self-contained HTML previews at a commit. Authenticated or remote previews need another runner integration.
- Execution is dispatched in GitHub by a person; the workspace does not trigger it yet.
- Draft pull requests in private repositories need a paid GitHub plan; on the free plan the branch is created and you can open the pull request yourself.
- Saved PRDs live in PostgreSQL checkpoints. Configure encryption, retention and access controls before using sensitive customer documents.
- Verified coverage across a whole plan stays at zero by design until every scenario has verified evidence.

## Contributing

Contributions are welcome. If this project is useful to you, consider giving it a ⭐.

See [CONTRIBUTING.md](CONTRIBUTING.md). Every change goes through a pull request with passing CI; nothing is merged automatically. Release notes are in [CHANGELOG.md](CHANGELOG.md).

