# M15 — Run history and requirement traceability

The private saved workspace adds a searchable history of the latest 20 runs.
Search matches repository names and run IDs. Framework and review-status filters
combine with search. Refresh reads the authenticated history endpoint again.
Run approval is labelled "Approved for execution" and is never treated as a
passing test result.

A requirement traceability table links each structured requirement to its review,
planned scenarios, saved approvals and historical verified evidence receipts.
Download traceability exports the same projection as JSON.

## Evidence rules

A receipt is displayed only when its scenario ID and full commit revision match
a loaded approval, its framework matches the run, and both artifact integrity and
generated execution verification flags are strictly true. Duplicate receipts for
the same scenario, revision and artifact are counted once. Approving a requirement
does not create execution evidence. Historical evidence never implies that current
code passes or that the full plan has verified coverage.

The view preserves requirements without scenarios or evidence. Loaded data is
bounded by the existing API limits of 100 approvals and 50 recent receipts. This
is a view of loaded history, not an exhaustive evidence inventory. No API,
authorization, database, execution or writeback behavior changes.

## Validation

Run the following when an execution environment is available:

```sh
npm run build:ui
node --test scripts/core.test.mjs scripts/steps.test.mjs scripts/dashboard.test.mjs
node --test scripts/review-ui.test.mjs
# Disposable migrated PostgreSQL and workspace workflow environment required
node --test scripts/workspace-ui.test.mjs
```

The model test cases were executed in an isolated JavaScript runtime during
preparation. Node test discovery, TypeScript/Vite build, browser tests and
PostgreSQL integration validation remain pending because the execution environment
was unavailable. GitHub Actions usage is also exhausted. Keep this milestone in
draft until those validations are completed.
