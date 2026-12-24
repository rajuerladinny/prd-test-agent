# Working on PRD Test Agent

Turns a PRD into human-approved browser tests, runs them, verifies the evidence and opens a draft pull request. FastAPI, LangGraph, PostgreSQL, React, Playwright, Cypress, Selenium. Python 3.12, Node 24. Follow `CONTRIBUTING.md`; `PROJECT_OVERVIEW.md` and `docs/GUIDE.md` give the background.

## Layout

- `backend/app.py` service entry point
- `backend/orchestration/` PRD analysis, approvals, execution, evidence and GitHub write-back
- `review/` React review interface
- `scripts/` Node runners and tests
- `docs/` one document per milestone

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -r backend/requirements.txt
npm install
npx playwright install chromium
npm start            # http://127.0.0.1:4173
```

## Checks before a pull request

```bash
python -m unittest backend.test_app backend.test_hardening backend.test_writeback
node --test scripts/core.test.mjs
npm run build:ui
```

With a disposable PostgreSQL database, also run the suite listed in `.github/workflows/orchestration.yml` with `ORCHESTRATION_TEST_DATABASE_URL` set.

## Project rules

- Keep every approval gate. Nothing may run, count as verified or reach a repository without the approval it needs today.
- Add a new numbered SQL migration for schema changes. Never edit one already on `main`.
- Add new backend test modules to the list in `.github/workflows/orchestration.yml`.
- No real customer PRDs, credentials or tokens in tests, fixtures or logs.

## Git

- Work on a branch and open a pull request. Do not push to `main`.
- Commit in the repo owner's name only, with no co-author or tool attribution lines.
- Never commit `.env` files, keys, local databases or build output.

## Handoff between AI tools

This project is worked on from more than one coding agent (Claude Code, Codex). `HANDOFF.md` in the repo root is how one picks up where the other stopped. It is git-ignored: never commit it.

**When you start:** if `HANDOFF.md` exists, read it, then run `git status`, `git diff` and `git log --oneline -5`. If the notes and the code disagree, trust the code and say so. Continue from "Next steps" unless the user asks for something else.

**While you work:** rewrite `HANDOFF.md` after each finished step, and before any long-running task. Do not wait for the end: a usage limit can stop the session without warning. Keep it under 60 lines, replace old notes instead of appending, and never put secrets or personal data in it.

Use this layout:

```markdown
# Handoff
Updated: <date, time, tool> | Branch: <branch>

## Goal
## Done
## In progress (files touched, what is half-finished)
## Decisions (and why)
## Checks run (command and result; say what was not run)
## Next steps (first one specific enough to start at once)
## Blockers or questions for the owner
```
