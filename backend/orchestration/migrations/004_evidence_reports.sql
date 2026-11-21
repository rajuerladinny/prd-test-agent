CREATE TABLE IF NOT EXISTS orchestration_evidence_reports (
    run_id uuid NOT NULL REFERENCES orchestration_runs(id) ON DELETE CASCADE,
    artifact_id bigint NOT NULL,
    scenario_id text NOT NULL,
    revision text NOT NULL,
    receipt jsonb NOT NULL,
    verified_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, artifact_id)
);
