-- Separate, digest-bound approvals for GitHub writeback and the draft pull requests they opened.
CREATE TABLE IF NOT EXISTS orchestration_writebacks (
    run_id uuid NOT NULL REFERENCES orchestration_runs(id) ON DELETE CASCADE,
    bundle_digest text NOT NULL CHECK (bundle_digest ~ '^[0-9a-f]{64}$'),
    repository text NOT NULL,
    base_branch text NOT NULL,
    head_branch text NOT NULL,
    approved_by text NOT NULL,
    approved_at timestamptz NOT NULL DEFAULT now(),
    status text NOT NULL DEFAULT 'approved' CHECK (status IN ('approved', 'creating', 'opened', 'failed')),
    pull_request_number integer,
    pull_request_url text,
    error text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, bundle_digest)
);
