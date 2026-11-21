# Multi-Agent Orchestration: Architecture and Milestones

> **Status (v0.4):** Milestones 1 to 8 of this plan are implemented: orchestration with PostgreSQL checkpoints, PRD analysis and review, GitHub code inspection, scenario planning, approved execution in three frameworks with verified evidence, a connected workspace (M12) and approval-gated draft pull request writeback (M13). Milestone 9, production hardening, is partly done: security headers, readiness checks and configuration warnings are in place; per-user authentication, tenancy, sandboxed runners and observability remain. This document was written before the work began; the sections below describe the target design.

## The product journey

A user uploads a PRD, connects an authorized GitHub repository at a pinned commit, and chooses Playwright, Cypress, or Selenium. The platform extracts requirements, inspects the repository, generates framework-specific tests, validates coverage, pauses for human approval, executes tests in an isolated runner, publishes evidence, and (after separate approval) creates a draft pull request. Tests never merge automatically.

```mermaid
flowchart TD
    A[React and TypeScript review UI] --> B[FastAPI workflow API]
    B --> C[LangGraph orchestrator]
    C --> D[PRD analysis agent]
    D --> E[Repository analysis agent]
    E --> F[Test generation agent]
    F --> G[Coverage and validation]
    G -->|Needs correction; bounded retries| F
    G -->|Valid| H{Reviewer approves execution?}
    H -->|No| I[Persist pending state]
    H -->|Yes| J[Isolated framework runner]
    J --> K[Results and evidence]
    K --> L{Approve GitHub writeback?}
    L -->|Yes| M[Draft pull request]
    L -->|No| N[Report only]
```

## Roles and boundaries

| Component | Responsibility | Implementation |
| --- | --- | --- |
| Orchestrator | Routes steps, saves checkpoints, handles retries and approvals | LangGraph on FastAPI |
| PRD Analysis Agent | Extracts uniquely identified requirements and ambiguities | LLM with validated Pydantic output |
| Code Analysis Agent | Reads only authorized repository paths and pinned revisions | GitHub integration and bounded context |
| Test Generation Agent | Produces reviewed, framework-specific scripts | LLM plus framework adapters |
| Coverage Review Agent | Maps requirements to assertions, detects missing scenarios | Structured checks with optional LLM critique |
| Execution service | Executes approved scripts and collects evidence | Sandboxed Playwright/Cypress/Selenium runner |
| Reporting service | Produces coverage and pass/fail/blocked evidence | Deterministic report generation |
| GitHub writeback service | Creates approved branches and draft PRs | GitHub App with least privilege |

**Not every role needs an autonomous LLM.** Execution, reporting, persistence and GitHub writeback should be deterministic services. Agents do not get unrestricted shell or repository-write permissions.

## State contract (planned)

Each workflow run has a unique ID, owner, pinned repository commit, selected framework, PRD digest, extracted requirements, ambiguity list, code context references, generated test artifacts, coverage review, approval decisions, execution status, evidence links, errors, retry counters and timestamps. Persist checkpoints in PostgreSQL; validate boundaries with Pydantic. Keep secrets out of prompts, logs and state snapshots.

## Failure handling and security

- Require explicit approval before test execution and again before GitHub writeback.
- Never automatically merge a PR.
- Use sandboxed runners with resource limits, restricted egress, no production secrets, and ephemeral filesystems.
- Apply bounded retries, timeouts, idempotency keys and resumable checkpoints.
- Pin repository revisions, minimize GitHub permissions and enforce repository allowlists.
- Treat PRD and repository content as untrusted; resist prompt injection and never execute generated commands during analysis.
- Distinguish **generated**, **validated**, **executed**, **passed**, **failed**, **blocked**, and **uncovered** statuses.

## Implementation milestones

1. **Repository audit and documentation (this PR):** capture existing behavior, architecture and migration plan without breaking current features.
2. **Orchestration foundation:** add LangGraph, typed workflow contracts, persistence, run APIs and unit tests behind a feature flag.
3. **PRD Analysis Agent:** structured requirement extraction, ambiguity reporting and traceability.
4. **GitHub Code Analysis Agent:** authorized GitHub App access, pinned commit analysis and safe file selection.
5. **Test Generation Agent:** reusable Playwright, Cypress and Selenium adapters and script validation.
6. **Coverage Review and approvals:** coverage mapping, bounded repair loops, persistent reviewer decisions.
7. **Isolated execution:** asynchronous workers, sandbox limits, framework runs and artifacts.
8. **Reporting and PR writeback:** downloadable evidence, audit trail and approval-gated draft PR creation.
9. **Production hardening:** authentication, tenancy, observability, load testing, CI gates, deployment and demo.

Each milestone follows: feature branch → implementation → automated tests → reviewable PR → checks and approval → merge. No milestone is marked complete without verified evidence.

## Current implementation baseline (verified from main branch files)

- React 19 / strict TypeScript review UI, built with Vite.
- FastAPI serves the review UI, `/draft` and `/health`.
- Existing PRD acceptance-criteria drafting, reviewer-editable steps and explicit approvals.
- Playwright, Cypress and Selenium test runners, evidence generation and GitHub Actions pilot integration.
- Single trusted-team deployment; tenant authentication, GitHub App installation and PR writeback remain future work.
- Existing README documents local setup, testing and pilot integration.

The orchestration work must extend this baseline rather than replace the existing runner or approval behavior.

## Acceptance criteria for milestone 2

- A versioned, typed run-state schema and graph with deterministic test fixtures.
- Durable checkpoints, restart/resume and idempotency tests.
- API endpoints to create, inspect, approve and resume a run, with auth strategy documented.
- Disabled-by-default feature flag so the existing review flow is unchanged.
- CI passing for existing Node, Python and UI checks plus new orchestration tests.
