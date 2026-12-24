-- M17: GitHub App installations bound to a team, and single-use connection states.
CREATE TABLE IF NOT EXISTS orchestration_github_states (
    nonce text PRIMARY KEY,
    owner_id text NOT NULL,
    purpose text NOT NULL CHECK (purpose IN ('install', 'authorize')),
    installation_id bigint,
    expires_at timestamptz NOT NULL,
    used_at timestamptz
);
CREATE TABLE IF NOT EXISTS orchestration_github_installations (
    owner_id text NOT NULL,
    installation_id bigint NOT NULL,
    account_login text NOT NULL,
    account_type text NOT NULL,
    connected_by text NOT NULL,       -- GitHub login of the person who proved access
    connected_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz,
    PRIMARY KEY (owner_id, installation_id)
);
