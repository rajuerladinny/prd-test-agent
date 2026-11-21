# Security Policy

## Reporting a vulnerability

Do not report security problems in public issues or pull requests. Use GitHub's private vulnerability reporting under the repository's **Security** tab, or contact the repository owner privately through GitHub.

Include steps to reproduce with made-up data and the possible impact. Never include real PRDs, tokens or customer data. Please allow reasonable time for a fix before any disclosure.

## Supported versions

Fixes are made on `main` and released with the next version.

## Design

PRD Test Agent is built so that an AI component cannot act on its own:

- **Approval gates**: requirements, executable scenarios and GitHub writeback each need a separate human approval, bound to exact content (commit SHA, assertions, bundle digest).
- **Separated credentials**: browser sign-in, API owner token, read-only runner token, GitHub read token and GitHub write token are distinct and checked server-side.
- **Verified evidence**: results count only after the server downloads the GitHub Actions artifact and checks its digest, pinned workflow, revision and scenario identity.
- **Least-privilege writeback**: allowlisted repositories, new branches only, files only under `qa/prd-test-agent/`, draft pull requests only, and no merge, approve, force-push or delete code path.
- **Untrusted content**: PRD and repository content are treated as data, escaped in reports and never executed during analysis.
- **Web protections**: same-origin checks for changes, Content Security Policy, `nosniff`, `X-Frame-Options: DENY`, no referrer, `no-store` on private responses, HSTS behind HTTPS.
- **Secrets**: never sent to the browser, never logged; `/ready` reports configuration problems without values.

## Operator responsibilities

- Serve the app over HTTPS only and set `REVIEW_ORIGIN` to its exact origin.
- Use long random values for `DEMO_PASSWORD` (16+ characters) and tokens (32+ characters), stored in the host's secret settings, and rotate them if exposed.
- Keep the runner token different from the owner token, and limit `WRITEBACK_REPOSITORIES` to repositories you intend to receive pull requests.
- Give GitHub tokens only the permissions their documents list, for only the repositories needed.
- Configure PostgreSQL encryption, backups, retention and access control before storing sensitive PRDs.
- The current sign-in identifies one trusted team, not individuals. Do not expose a deployment to people outside that team.

Reports are especially welcome about: bypassing an approval gate, making unverified evidence count as verified, writing outside the allowed folder or repositories, leaking a token, and cross-site request or scripting issues in the workspace.
