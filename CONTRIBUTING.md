# Contributing to PRD Test Agent

## Ground rules

- Every change goes through a pull request with passing CI. Nothing is merged automatically, and the agent itself never merges.
- Keep human approval gates intact. A change must not let tests run, evidence count as verified, or code reach a repository without the approvals that exist today.
- Never put real customer PRDs, credentials or tokens in issues, tests, fixtures or logs.
- Report security problems privately, as described in [SECURITY.md](SECURITY.md).

## Set up

Requires Python 3.12, Node.js 24 and npm. PostgreSQL 16 is needed for the saved workspace and its integration tests.

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -r backend/requirements.txt
npm install
npx playwright install chromium
npm start
```

## Before you open a pull request

```bash
python -m unittest backend.test_app backend.test_hardening backend.test_writeback
node --test scripts/core.test.mjs
npm run build:ui
```

With a disposable PostgreSQL database, also run the full suite listed in `.github/workflows/orchestration.yml` with `ORCHESTRATION_TEST_DATABASE_URL` set.

- Add tests for any behaviour you change, including the failure paths.
- Add a new numbered migration for schema changes; never edit one that is already on `main`.
- New backend test modules must be added to the unittest list in `.github/workflows/orchestration.yml`.
- Update the README and the relevant document in `docs/` when you add a setting, route or visible feature.

## Pull requests

Describe what changed, why, and how you tested it, and link the milestone document if there is one. Keep pull requests focused; split large milestones into increments that each pass CI.

## Licence

This project uses the [Apache License 2.0](LICENSE). Contributions are accepted under the same licence.
