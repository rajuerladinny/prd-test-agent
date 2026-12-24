# Project Overview: PRD Test Agent

A map of the codebase. For what the product does and how to run it, start with the [README](README.md).

## Tech stack

| Layer | Technology |
|---|---|
| Review UI | React 19, strict TypeScript, Vite |
| API | Python 3.12, FastAPI, Pydantic |
| Orchestration | LangGraph with PostgreSQL checkpoints (`langgraph-checkpoint-postgres`), psycopg 3 |
| Test execution | Node.js 24 with Playwright, Cypress and Selenium WebDriver |
| CI and execution environment | GitHub Actions (also shipped as a composite action in `action.yml`) |
| Deployment | One Docker image; Render blueprint in `render.yaml` |
| Optional AI | Anthropic or OpenAI for `npm run draft`; OpenAI for the review page |

## Directory layout

```
backend/                     FastAPI service
  app.py                     App entry: middleware, /health, /ready, /draft, static UI
  hardening.py               Security headers, request IDs, access logs, readiness and config checks
  private_demo_auth.py       HTTP Basic gate and same-origin checks for a private deployment
  drafting.py                Acceptance-criteria parsing and optional AI step drafting
  workspace.py               Saved-workspace API: recent runs, approvals, verified reports
  setup_workspace.py         Applies every migration and the LangGraph checkpoint tables
  orchestration/             Multi-step workflow (see below)
  test_*.py                  Python test suites (unittest)
review/                      React app
  main.tsx                   Overview, Design tests and Saved workspace pages
  overview/                  First page: purpose, replay of recorded runs, flow and comparison
  components/                Design tests: requirements form, scenario review and editor, export
  workspace/                 Saved workspace: requirement review, scenario approval, evidence, writeback
scripts/                     Node runners and CI fixtures
  run.mjs                    CLI runner for a reviewed plan (npm test)
  adapters.mjs, selenium.mjs Framework adapters that generate and execute tests
  approved-*.mjs             Runners for approved, revision-bound scenarios in GitHub Actions
  prepare-pilot.mjs, pilot-summary.mjs   Composite action steps
  *_fixture.py, fetch-*.py   CI fixtures and runner-side contract fetchers
  quote-bugs.mjs, quote-run.mjs, record-sample-report.mjs   Planted insurance bugs and the recorded runs on the Overview page
demo/index.html              Bundled order page used by the regression exercise
demo/quote.html              Made-up home insurance quote page
examples/                    Example PRDs, reviewed plans and recorded runs
docs/                        Guide, architecture and one document per milestone
.github/workflows/           CI, approved execution and evidence workflows
action.yml                   Composite GitHub Action for team pilots
```

## Orchestration modules (`backend/orchestration/`)

| Stage | Modules |
|---|---|
| API and identity | `router.py` (owner and runner credentials, feature flag), `state.py`, `storage.py`, `service.py` |
| Workflow engine | `graph.py`, `checkpoints.py`, `initialize.py`, `migrations/` |
| PRD analysis and review | `prd_analysis.py`, `review.py`, `review_service.py` |
| Repository analysis | `github_analysis.py`, `code_traceability.py` |
| Scenarios and generated code | `scenario_planning.py`, `scenario_service.py`, `scenario_specifications.py`, `test_generation.py`, `generation_service.py`, `reviewed_code.py`, `reviewed_code_service.py` |
| Coverage and handoff | `coverage_review.py`, `coverage_service.py`, `execution_readiness.py`, `execution_handoff.py`, `handoff_service.py`, `runner_adapter.py`, `preview_reporting.py` |
| Approved execution | `approved_playwright.py` (approvals for all three frameworks and runner exports) |
| Evidence | `evidence_validation.py`, `github_provenance.py`, `github_run_fetch.py`, `github_artifact_listing.py`, `result_artifact_parser.py`, `verified_artifact.py` |
| Writeback | `writeback_bundle.py` (deterministic bundle), `github_writeback.py` (draft pull request client), `writeback.py` (approval gates and API) |

## Database

Migrations in `backend/orchestration/migrations/`, applied in order by `python -m backend.setup_workspace`:

| Migration | Table | Holds |
|---|---|---|
| 001 | `orchestration_runs` | Runs, owner, status, idempotency keys |
| 002 | `orchestration_requirement_reviews` | One decision per requirement |
| 003 | `orchestration_scenario_approvals` | Immutable approved scenario snapshots per commit |
| 004 | `orchestration_evidence_reports` | Verified artifact receipts |
| 005 | `orchestration_writebacks` | Digest-bound writeback approvals and the pull requests they opened |

LangGraph keeps its own checkpoint tables, created by `setup_checkpoints()`.

## Trust boundaries

- **Browser owner**: HTTP Basic sign-in (`PRIVATE_DEMO_AUTH`), mapped to the single team identity; every change must come from `REVIEW_ORIGIN`.
- **API owner**: `ORCHESTRATION_API_TOKEN` bearer token.
- **Runner**: `ORCHESTRATION_RUNNER_READ_TOKEN`, accepted only on the approved-scenario export routes.
- **GitHub read**: `GITHUB_ACTIONS_READ_TOKEN`, used server-side to verify workflow runs and artifacts.
- **GitHub write**: `WRITEBACK_GITHUB_TOKEN`, used only by `github_writeback.py`, only for allowlisted repositories.

## Tests

Python suites live next to the code as `backend/test_*.py` and run with `python -m unittest`; `test_orchestration_postgres.py` needs `ORCHESTRATION_TEST_DATABASE_URL`. Node checks are `scripts/core.test.mjs`, `scripts/review-ui.test.mjs` and `scripts/workspace-ui.test.mjs` (a real-browser test of the saved workspace). The CI workflows are listed in the README.
