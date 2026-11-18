# Milestone 2 implementation status

**Increment 2:** PostgreSQL run records, atomic approval transitions, and opt-in single-team bearer authentication have been added to the draft PR.

Implemented:
- LangGraph deterministic PRD parsing and Pydantic run contracts.
- PostgreSQL-backed run records and restart-safe retrieval after deployment restarts.
- Atomic approval transition (prevents double approval).
- Feature-flagged FastAPI endpoints, disabled by default.
- Interim single-team bearer authentication and owner-scoped SQL queries.
- Mock-based unit tests for authentication, persistence delegation and transitions.

Still pending for a completed production milestone:
- LangGraph-native checkpoint saver and resumable multi-node workflows.
- Per-user OIDC/JWT authentication and multi-tenant authorization.
- Request idempotency, worker queue, retries, and integration tests with live PostgreSQL.
- Automated test execution/CI confirmation.

## Local configuration (trusted development only)

Install requirements, apply `backend/orchestration/migrations/001_runs.sql` to a dedicated PostgreSQL database, and configure:

```bash
export ENABLE_ORCHESTRATION=true
export ORCHESTRATION_DATABASE_URL='postgresql://...'
export ORCHESTRATION_API_TOKEN='replace-with-long-random-secret'
```

Call `POST /api/orchestration/runs` with an `Authorization: Bearer ...` header and a JSON payload containing `prd` and `framework`. Fetch via `GET /api/orchestration/runs/{id}` and decide via `POST /api/orchestration/runs/{id}/approval`.

The existing `/draft` endpoint is unchanged. **Do not expose this experimental API to the public Internet.** The static bearer token is for a single trusted team only.
