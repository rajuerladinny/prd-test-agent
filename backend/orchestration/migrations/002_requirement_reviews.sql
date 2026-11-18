-- Persist review decisions against a run and its source requirement IDs.
CREATE TABLE IF NOT EXISTS orchestration_requirement_reviews (
    run_id uuid NOT NULL REFERENCES orchestration_runs(id) ON DELETE CASCADE,
    requirement_id text NOT NULL,
    decision text NOT NULL CHECK (decision IN ('approved', 'rejected', 'needs_clarification')),
    reason text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, requirement_id)
);
CREATE INDEX IF NOT EXISTS orchestration_requirement_reviews_run_idx
ON orchestration_requirement_reviews (run_id);
