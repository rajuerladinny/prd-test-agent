# Milestone 2: Orchestration foundation — development status

This **draft PR** extends the existing FastAPI and React review app without replacing the three-framework test runners.

## Implemented in this branch
- LangGraph graph for deterministic extraction of existing Markdown acceptance criteria.
- PostgreSQL-backed run records, owner-scoped retrieval, atomic approval updates and request idempotency keys.
- Native LangGraph `PostgresSaver` checkpoints with stable run IDs as `thread_id`.
- Authenticated, feature-flagged create/get/approve/checkpoint endpoints.
- Mock-based Python unit tests and GitHub Actions workflow.

## Operator setup (trusted local environment only)

1. Install `backend/requirements.txt`.
2. Apply `backend/orchestration/migrations/001_runs.sql` to a dedicated PostgreSQL database.
3. Set `ORCHESTRATION_DATABASE_URL` and run `python -m backend.orchestration.initialize` to create LangGraph's own checkpoint tables.
4. Configure `ORCHESTRATION_API_TOKEN` to a long random value.
5. Set `ENABLE_ORCHESTRATION=true` only for trusted local testing.
6. Run `python -m unittest backend.test_app backend.test_orchestration`.

### Example request
```bash
curl -X POST http://127.0.0.1:4173/api/orchestration/runs \
  -H 'Authorization: Bearer YOUR_LOCAL_TOKEN' \
  -H 'Idempotency-Key: example-login-001' \
  -H 'Content-Type: application/json' \
  -d '{"prd":"## Acceptance criteria\n- Login succeeds with valid credentials","framework":"playwright"}'
```

After creation, use `GET /api/orchestration/runs/{id}` or `GET /api/orchestration/runs/{id}/checkpoint` with the same authorization header. `POST /api/orchestration/runs/{id}/approval` accepts `{"approved":true}` or `{"approved":false}`.

## Limitations and next gates

- The graph currently has **one analysis node** and a terminal state; checkpoints are persisted and inspectable, but multi-node pause/resume and replay are **not implemented**.
- The initial idempotency implementation prevents duplicate stored runs, but duplicate requests may still repeat deterministic analysis and write unused checkpoints. A reservation-first flow is needed before adding costly or side-effectful agents.
- No retry/backoff policy or worker queue exists yet.
- The bearer token identifies one trusted team, not individual users. Add OIDC/JWT and per-user authorization before any multi-tenant deployment.
- The PRD content is persisted inside checkpoint data. Configure database encryption, retention and access controls before accepting sensitive customer PRDs.
- Live PostgreSQL integration tests, dependency installation, and GitHub Actions results must be verified before marking this milestone complete.
- Do not auto-merge PR #6; PR #5 remains its base dependency until integrated.

## Next work

Implement reservation-first idempotency, interrupt/resume graph semantics, bounded retry handling, and PostgreSQL integration tests. Once CI passes, review and merge milestones in dependency order.
