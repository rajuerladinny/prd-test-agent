# Changelog

## Unreleased

### Added
- **Draft from the page**: `npm run draft` reads a PRD and a page (URL or HTML file), and writes `plan.json` with every test unapproved. It works with Anthropic or OpenAI keys, has a spending limit per run, and leaves a test empty with the reason when the page cannot prove it. No server or database.
- `npm run measure:draft` reports how many drafted demo tests pass without editing and which planted bugs they catch. The **Measure AI drafts** workflow runs it from GitHub, only when someone starts it.
- `npm test -- <prd> <plan> --page <file>` runs a plan against an HTML file. Notes in a plan appear in the report.
- **Form steps**: `fill`, `select` and `check` in Playwright, Cypress and Selenium, the step editor, AI drafting and downloaded test files.
- **Home insurance example**: a quote page with 11 requirements, and a CI check that five planted bugs are caught by the right requirement.
- **Overview page**: what the agent is for, how it differs from asking an AI agent, the five-step flow, and recorded runs of each planted bug.
- Security guidelines for test data, the GitHub Action and AI drafting.
- Apache 2.0 licence.
- **Connect GitHub (M17)**: teams install the PRD Test Agent GitHub App on the repositories they choose. Ownership is verified through GitHub authorization before an installation is bound; every call uses a short-lived token narrowed to one repository and the permissions it needs. Private connected repositories can now be read for code traceability. New `/api/orchestration/github` routes, migration 006 and a **Connect GitHub** panel in the saved workspace.
- **Test files in the pull request**: one Playwright, Cypress or Selenium test per approved scenario, under `qa/prd-test-agent/<run>/tests/`, covered by the approval digest.
- Paste a GitHub repository link (or `owner/name`) when starting a run.
- A GitHub link in the live demo.
- **Test files for your repository** (public demo too): paste a public GitHub repository link and download the approved scenarios as Playwright, Cypress or Selenium files placed in that repository's test folder. Read-only, nothing stored. New `POST /api/repository/preview`.

### Changed
- The Overview page replays recorded runs step by step on a copy of the quote page, with pause and replay. It respects the reduced-motion setting.
- New interface: three clear steps for designing tests, with each test shown as plain sentences before editing. The saved workspace shares the new design. The colours are graphite, so green and red only mean passed and failed.
- Cypress 15.21.2 and Vite 7.3.8, which clear every known dependency security warning.
- Without `TARGET_URL`, the runner answers unknown paths with 404. It used to show the order demo, so a plan could be tested on the wrong page.

## 0.4.0

### Added
- **Approval-gated draft pull request writeback (M13)**: preview the exact report files built from saved state, approve them by digest and base branch, then open a draft pull request in an allowlisted repository. New `/api/orchestration/runs/{id}/writeback` routes, migration 005 and a **Publish to GitHub** section in the saved workspace.
- **Connected private workspace (M12)**: create and resume runs, review requirements, save scenario approvals and verify evidence in the browser, with receipts saved in PostgreSQL.
- `GET /ready`: configured features, database reachability and configuration problems, without secret values.
- Security headers on every response (Content Security Policy, `nosniff`, framing and referrer rules, HSTS behind HTTPS), request IDs and access logs without bodies or credentials.
- Startup warnings for missing or unsafe settings.
- Dependabot for Python, npm and GitHub Actions.
- README, project overview, guide, contributing and security documents.

### Fixed
- Saving a verified report for an artifact already saved under another scenario now returns 409 instead of reporting success without saving.

### Changed
- Version 0.4.0 in one place (`backend/__init__.py`), also used by the API docs and `/ready`.
- The container no longer sends a `Server` header.

## 0.3.0 and earlier

Milestones 1 to 11: reviewed requirements to Playwright, Cypress and Selenium tests; the React review UI and FastAPI backend; LangGraph orchestration with PostgreSQL checkpoints; PRD analysis and review; GitHub code inspection; scenario planning; coverage review; execution handoff; verified artifacts; approved Playwright, Cypress and Selenium batches; and the private Render demo. Each is described in `docs/`.
