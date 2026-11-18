# Milestone 4: GitHub Code Analysis Agent — Foundation

Status: initial implementation; not yet production-ready.

## Implemented
- `POST /api/orchestration/repository/inspect` behind existing orchestration feature flag and bearer token.
- Input: `repository` (owner/name), immutable 40-character commit SHA in `revision`, and 1–20 explicitly selected `paths`.
- GitHub API fetches **public repository** source files at the supplied revision; reports missing paths separately.
- Validates relative paths; rejects duplicate, traversal, binary/non-UTF-8 and >250 KB files.
- No code execution, shell commands, write permissions or arbitrary host URLs.
- Offline tests validate paths, revision pinning and duplicate rejection.

## Candidate code traceability
- `POST /api/orchestration/repository/traceability` accepts a structured PRD analysis and a repository snapshot.
- Returns requirement IDs, source lines, and ranked matching code lines pinned to the same commit SHA.
- All results are **candidate_only**; lexical matching is not proof of implemented behavior or automated test coverage.
- The traceability endpoint currently accepts a client-supplied snapshot; it is not a trusted attestation of repository content.

## Limitations / next gates
- Does not authenticate private repositories. Use a GitHub App with minimum repository contents read permission, installation-scoped tokens, secure token storage and access checks.
- No repository-wide discovery/indexing, semantic verification or automated test generation yet.
- The response is source data, not a guarantee of correctness or security.
- Implement streaming response size limits before enabling untrusted large repositories.
- Add GitHub API error mapping (403/429/5xx), retry/backoff, rate limiting, observability and audit logging.
- Do not merge until all required CI checks pass.
