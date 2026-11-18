-- Apply with psql against a dedicated PostgreSQL database before enabling orchestration.
CREATE TABLE IF NOT EXISTS orchestration_runs (
    id uuid PRIMARY KEY,
    owner_id text NOT NULL,
    status text NOT NULL CHECK (status IN (
        'created', 'analyzing', 'awaiting_approval', 'approved', 'rejected', 'failed'
    )),
    data jsonb NOT NULL,
    idempotency_key text,
    request_digest text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT orchestration_runs_key_length CHECK (idempotency_key IS NULL OR length(idempotency_key) BETWEEN 1 AND 128)
);
-- Existing development databases created with an earlier draft schema need this migration:
ALTER TABLE orchestration_runs ADD COLUMN IF NOT EXISTS idempotency_key text;
ALTER TABLE orchestration_runs ADD COLUMN IF NOT EXISTS request_digest text;
CREATE UNIQUE INDEX IF NOT EXISTS orchestration_runs_owner_key_idx
ON orchestration_runs (owner_id, idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS orchestration_runs_owner_created_idx
ON orchestration_runs (owner_id, created_at DESC);
