-- Apply with psql against a dedicated database before enabling orchestration.
CREATE TABLE IF NOT EXISTS orchestration_runs (
    id uuid PRIMARY KEY,
    owner_id text NOT NULL,
    status text NOT NULL CHECK (status IN (
        'created', 'analyzing', 'awaiting_approval', 'approved', 'rejected', 'failed'
    )),
    data jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS orchestration_runs_owner_created_idx
ON orchestration_runs (owner_id, created_at DESC);
