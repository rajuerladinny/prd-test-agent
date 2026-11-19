CREATE TABLE IF NOT EXISTS orchestration_scenario_approvals (
    run_id uuid NOT NULL REFERENCES orchestration_runs(id) ON DELETE CASCADE,
    scenario_id text NOT NULL,
    revision text NOT NULL CHECK (revision ~ '^[0-9a-f]{40}$'),
    snapshot jsonb NOT NULL,
    approved_by text NOT NULL,
    approved_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, scenario_id, revision)
);
