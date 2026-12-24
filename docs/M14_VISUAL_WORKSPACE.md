# M14 — Visual test workspace

The review screen now provides responsive workspace navigation, a guided design
workflow, live requirement and approval counts, scenario search and status filters,
and a visual test-step editor. It uses the existing React and TypeScript frontend
and FastAPI APIs without adding dependencies.

## Review behavior

- Draft plans support open, click, reload, text and hidden actions.
- Saved scenario approvals support the existing click, reload and text interactions.
- Add, edit, reorder and remove steps with the shared `StepBuilder` component.
- Editing a draft step clears its approval. The existing validation still runs
  before approval and rejects incomplete or unsafe plans.
- Advanced JSON remains available. Unrecognized data stays in JSON mode so the
  visual editor cannot silently remove fields it does not understand.
- Export can include unapproved drafts. The approval flag remains explicit, and
  the existing runner enforces its execution contract. Export does not run tests.
- The public demo retains its guided tour and recorded sample reports. Private
  workspace APIs remain unavailable in public mode. Editing the demo does not
  create a verified execution result.

## Validation

```sh
npm run build:ui
node --test scripts/core.test.mjs scripts/steps.test.mjs
node --test scripts/review-ui.test.mjs
python -m unittest discover -s backend -t .
```

The browser tests require the Python dependencies and Playwright Chromium, or a
compatible executable supplied through `CHROMIUM_PATH`. They cover editing,
approval invalidation, reordering, filtering, framework export, mobile overflow,
the public tour, and the recorded regression screenshot. The codec tests cover
both existing payload formats and rejection of unsupported data.

With a disposable, migrated PostgreSQL workspace and the environment configured as
in `.github/workflows/workspace-producer.yml`, run
`node --test scripts/workspace-ui.test.mjs`. It saves visual text/reload steps,
checks the exported approval contract, executes that scenario locally and resumes
the saved run. PostgreSQL integration tests require a separate disposable database
through `ORCHESTRATION_TEST_DATABASE_URL`, without the workspace migrations.

GitHub Actions quota was unavailable during this milestone. Local validation does
not establish that hosted workflows, connected evidence verification or deployment
have passed. Those checks remain release gates when Actions is available.
