# PRD Test Agent

**▶ Live demo:** https://prd-test-agent-demo.onrender.com (public and read-only: a sample PRD, the review and approval flow, a recorded test report including a caught regression, and a guided tour. The free server may take about a minute to wake up.)

[![PRD feature tests](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/feature-tests.yml/badge.svg)](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/feature-tests.yml)
[![Orchestration checks](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/orchestration.yml/badge.svg)](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/orchestration.yml)
[![Connected workspace](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/workspace-checks.yml/badge.svg)](https://github.com/rajuerladinny/prd-test-agent/actions/workflows/workspace-checks.yml)
![React 19](https://img.shields.io/badge/React-19-149eca?logo=react&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-PostgreSQL%20checkpoints-1c3c3c)
![Playwright · Cypress · Selenium](https://img.shields.io/badge/tests-Playwright%20%C2%B7%20Cypress%20%C2%B7%20Selenium-2ea44f)

An AI-assisted QA agent that turns a product requirements document (PRD) into **human-approved browser tests**, runs them with **Playwright, Cypress or Selenium**, verifies the results through **GitHub Actions provenance**, and hands the evidence back to the team as a **draft pull request**. Every step that matters waits for a person: nothing runs, and nothing is written to a repository, without an explicit approval.

> **Status:** v0.4, a working single-team service. Requirement analysis, review, scenario approval, execution in three frameworks, verified evidence and approval-gated draft pull requests are built and covered by CI. Teams can connect their own repositories through the GitHub App. Per-user sign-in and running arbitrary customer previews in a sandbox are not built yet; see [Limitations](#limitations).

## Contents

- [The problem](#the-problem)
- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Deploy](#deploy)
- [API](#api)
- [Security model](#security-model)
- [Development and CI](#development-and-ci)
- [Roadmap](#roadmap)
- [Limitations](#limitations)
- [Contributing](#contributing)

## The problem

Teams write acceptance criteria in a PRD, then someone rewrites them by hand as test scripts, and the link between "what we promised" and "what we tested" is lost. AI can draft tests quickly, but unreviewed AI tests that pass prove little, and AI tools with write access to a repository are a risk.

PRD Test Agent keeps the speed and removes the guesswork:

| Question | How the agent answers it |
|---|---|
| Which requirements does this PRD actually contain? | Extracts every acceptance criterion with a stable ID (`REQ-001`) and its PRD line, and flags vague wording ("fast", "intuitive") as questions instead of guessing. |
| Did a person agree with each requirement? | Every requirement needs an approve, reject or needs-clarification decision, with a reason for anything not approved. |
| What exactly will the test do? | A reviewer approves each scenario's steps and expected text, bound to an exact Git commit. Changing them afterwards needs a new approval. |
| Did the test really run and pass? | Results are trusted only after the server downloads the GitHub Actions artifact itself and checks its digest, workflow and revision. |
| Where is the proof? | A separate approval opens a **draft** pull request with a requirement-to-evidence report. It is never merged automatically. |

## What it does

### Quick draft (no database needed)

- Upload a Markdown PRD; get one editable scenario per acceptance criterion.
- Optional AI-assisted drafting of steps with your OpenAI key; without one, you write the steps.
- Choose **Playwright, Cypress or Selenium**, approve each scenario, download the reviewed plan.
- **Test files for your repository:** paste a public GitHub repository link. The agent reads its layout (default branch, test folders, `package.json`), suggests the matching framework, and builds one ready-to-run test file per approved scenario in the right folder, downloadable as a .zip. Read-only: nothing is written to GitHub and nothing is stored.
- Run it locally or in CI with `npm test`, or in another repository through the included [GitHub Action](action.yml). Each run writes generated TypeScript specs, `results.json`, a Markdown report and screenshots.

### Saved workspace (PostgreSQL)

1. **Analyze**: a LangGraph workflow extracts requirements and ambiguity questions and checkpoints the run.
2. **Review**: decide on every requirement; then approve and lock the run.
3. **Plan**: positive, negative and edge-case scenario candidates per approved requirement.
4. **Approve scenarios**: steps (click, reload, visible-text checks), expected text and commit, saved immutably.
5. **Execute**: GitHub Actions runs the approved scenarios in a fresh browser with a separate read-only credential.
6. **Verify**: enter the run and artifact IDs; the server downloads and checks the evidence before saving a receipt.
7. **Publish**: preview the exact files (one test file per approved scenario, plus the review and evidence), approve them, and open a draft pull request in the repository.

**Connect GitHub:** paste your repository link, install the PRD Test Agent GitHub App on the repositories you choose, and the approved tests are added there as a draft pull request. No personal tokens; each GitHub call uses a short-lived token for one repository. See [docs/M17_CONNECT_GITHUB.md](docs/M17_CONNECT_GITHUB.md).

## How it works

```mermaid
flowchart TD
    A[React 19 + TypeScript workspace] --> B[FastAPI API]
    B --> C[LangGraph orchestrator<br/>PostgreSQL checkpoints]
    C --> D[PRD analysis<br/>requirement IDs and questions]
    D --> E{Human review of<br/>every requirement}
    E -->|approved| F[Scenario planning<br/>positive, negative, edge]
    F --> G{Human approval of<br/>steps, assertions, commit}
    G --> H[GitHub Actions runner<br/>Playwright, Cypress or Selenium]
    H --> I[Evidence artifact]
    I --> J[Server-side verification<br/>digest, workflow, revision]
    J --> K{Separate approval of<br/>the exact report files}
    K -->|approved| L[Draft pull request<br/>never merged automatically]
```

Not every step is an AI agent. Analysis, planning and coverage review are deterministic today, with optional AI drafting; execution, verification, reporting and GitHub writeback are deterministic services with narrow permissions. Agents never get shell access or repository write access. The full design and the milestone history are in [docs/MULTI_AGENT_ORCHESTRATION.md](docs/MULTI_AGENT_ORCHESTRATION.md).

### Approval-gated writeback

```mermaid
flowchart LR
    A[Saved review, approvals<br/>and verified receipts] --> B[Build bundle<br/>README.md + traceability.json]
    B --> C[SHA-256 digest]
    C --> D{Human approves<br/>this digest and base branch}
    D --> E[Reserve the approval]
    E --> F[New branch under<br/>qa/prd-test-agent/]
    F --> G[Draft pull request]
```

Any change to the run after approval produces a new digest, so an approval can never be reused for different content. See [docs/M13_GITHUB_WRITEBACK.md](docs/M13_GITHUB_WRITEBACK.md).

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

Open http://127.0.0.1:4173 and choose **Load demo**. Review both scenarios, tick each approval and download the plan. Then run it:

```bash
npm test -- examples/feature.md /path/to/plan.json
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
| `OPENAI_API_KEY`, `OPENAI_MODEL` | AI-assisted drafting | Optional. Without them, steps start empty for you to write. |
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

Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## Development and CI

```bash
python -m unittest backend.test_app backend.test_hardening backend.test_writeback   # fast backend checks
node --test scripts/core.test.mjs                                                   # runner unit checks
npm run build:ui                                                                    # strict TypeScript + Vite build
```

The full backend suite runs against a real PostgreSQL service in CI. Every pull request runs:

| Workflow | What it proves |
|---|---|
| PRD feature tests | The demo plan passes in Playwright, Cypress and Selenium, and a deliberately broken feature fails |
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
- [ ] Trigger approved GitHub Actions runs from the workspace instead of by hand
- [x] Connect GitHub: GitHub App installation with verified ownership and per-repository tokens; approved tests added to the repository as a draft pull request
- [ ] Per-user sign-in (OIDC)
- [ ] Sandboxed runners for arbitrary customer previews
- [ ] LLM-assisted requirement extraction with cited evidence
- [ ] Metrics and tracing (OpenTelemetry), load tests

## Limitations

- One trusted team per deployment. The browser sign-in is HTTP Basic, not per-user accounts.
- Approved execution supports click, reload and visible-text checks on self-contained HTML previews at a commit. Authenticated or remote previews need another runner integration.
- Execution is dispatched in GitHub by a person; the workspace does not trigger it yet.
- Draft pull requests in private repositories need a paid GitHub plan; on the free plan the branch is created and you can open the pull request yourself.
- Saved PRDs live in PostgreSQL checkpoints. Configure encryption, retention and access controls before using sensitive customer documents.
- Verified coverage across a whole plan stays at zero by design until every scenario has verified evidence.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Every change goes through a pull request with passing CI; nothing is merged automatically. Release notes are in [CHANGELOG.md](CHANGELOG.md).

