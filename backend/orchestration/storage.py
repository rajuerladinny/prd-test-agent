"""PostgreSQL-backed workflow run records and atomic state transitions."""
import hashlib
import json
import os
from uuid import UUID
import psycopg
from psycopg.rows import dict_row
from fastapi import HTTPException
from .state import RunStatus, RunView


def connection():
    dsn = os.getenv("ORCHESTRATION_DATABASE_URL")
    if not dsn:
        raise HTTPException(503, "Orchestration database is not configured")
    return psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5)


def decode(row):
    if row is None:
        raise HTTPException(404, "Run not found")
    data = row["data"]
    if isinstance(data, str):
        data = json.loads(data)
    return RunView.model_validate(data)


def insert_run(run: RunView, owner: str, key: str | None = None, digest: str | None = None):
    """One transaction ensures identical retries return the original run.

    A reused key with a different request body is a conflict, not a new run.
    """
    with connection() as conn:
        with conn.cursor() as cur:
            if key is None:
                cur.execute(
                    "INSERT INTO orchestration_runs (id, owner_id, status, data) VALUES (%s, %s, %s, %s::jsonb)",
                    (run.id, owner, run.status.value, run.model_dump_json()),
                )
                return run
            cur.execute(
                """INSERT INTO orchestration_runs
                (id, owner_id, status, data, idempotency_key, request_digest)
                VALUES (%s, %s, %s, %s::jsonb, %s, %s)
                ON CONFLICT (owner_id, idempotency_key) WHERE idempotency_key IS NOT NULL
                DO NOTHING RETURNING data""",
                (run.id, owner, run.status.value, run.model_dump_json(), key, digest),
            )
            inserted = cur.fetchone()
            if inserted is not None:
                return decode(inserted)
            cur.execute(
                """SELECT data, request_digest FROM orchestration_runs
                WHERE owner_id = %s AND idempotency_key = %s""",
                (owner, key),
            )
            existing = cur.fetchone()
            if existing is None:
                raise HTTPException(409, "Concurrent idempotency conflict; retry")
            if existing["request_digest"] != digest:
                raise HTTPException(409, "Idempotency key was used for a different request")
            return decode(existing)


def read_run(run_id: UUID, owner: str):
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT data FROM orchestration_runs WHERE id = %s AND owner_id = %s", (run_id, owner))
            return decode(cur.fetchone())


def update_approval(run_id: UUID, owner: str, approved: bool):
    status = RunStatus.APPROVED if approved else RunStatus.REJECTED
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """UPDATE orchestration_runs
                SET status = %s, data = jsonb_set(data, '{status}', to_jsonb(%s::text)), updated_at = now()
                WHERE id = %s AND owner_id = %s AND status = %s
                RETURNING data""",
                (status.value, status.value, run_id, owner, RunStatus.AWAITING_APPROVAL.value),
            )
            row = cur.fetchone()
            if row is not None:
                return decode(row)
            cur.execute("SELECT status FROM orchestration_runs WHERE id = %s AND owner_id = %s", (run_id, owner))
            if cur.fetchone() is None:
                raise HTTPException(404, "Run not found")
            raise HTTPException(409, "Run is not awaiting approval")
