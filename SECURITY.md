# Security Policy

## Reporting a vulnerability

Do not report security problems in public issues or pull requests. Use **Report a vulnerability** under the repository's **Security** tab. If that button is missing, contact the [repository owner](https://github.com/rajuerladinny) and ask for a private channel, without describing the problem in public.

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

## Data to keep out

This repository is public. Generated tests, plans, reports and screenshots are also easy to share by accident.

- Use made-up names, addresses and policy details in every PRD, plan and test. Values in **Fill in field** steps are saved as plain text in the plan, the generated test and the report.
- Never put a password, card number, token or real customer record in a step. Tests that need sign-in are not supported yet.
- Test against a preview with sample data, never against production.
- Screenshots show the whole visible page. Check them before you share a report outside your team.
- Never commit `.env` files or keys. If a secret is ever committed, revoke it first. Deleting the commit does not make it safe.

## Using the GitHub Action safely

- Pin the Action to a full commit SHA that you have reviewed, not to a branch.
- Give the job only `contents: read`. The Action needs no secrets and no write access.
- Use the `pull_request` trigger. Do not use `pull_request_target` to check out and test code from forks, because that exposes your secrets to it.
- Protect the approved plan. Require a review for changes to `plan.json`, for example with a CODEOWNERS rule, because anyone who can edit that file can mark a step as approved.
- Point `preview-url` only at a preview you control.
- Artifacts can be downloaded by anyone who can read the repository. In a public repository, that is everyone signed in to GitHub.

## Using AI drafting safely

- `npm run draft` sends the PRD and a description of the page (labels, options, test IDs, visible text and the page's path and query) to the AI provider whose key you set. Use `--dry-run` to see it first. Use a preview with made-up data, because visible text is included. Check how long the provider keeps data for the model you choose.
- In the review page, AI drafting is off unless you set `OPENAI_API_KEY` and `OPENAI_MODEL`. When it is on, choosing **Draft plan** sends the acceptance criteria and page details to OpenAI. Check that your organization allows this first.
- Drafts always arrive unapproved. Read every step, and check that the final assertion really proves the requirement.
- A PRD can contain text that tries to instruct the AI. The result is limited to the listed step types and same-site paths, and still needs your approval.
- Set a spending limit with your AI provider too. `--max-cost` limits one run of `npm run draft`, not your account.

## Operator responsibilities

- Serve the app over HTTPS only and set `REVIEW_ORIGIN` to its exact origin.
- Use long random values for `DEMO_PASSWORD` (16+ characters) and tokens (32+ characters), stored in the host's secret settings, and rotate them if exposed.
- Keep the runner token different from the owner token, and limit `WRITEBACK_REPOSITORIES` to repositories you intend to receive pull requests.
- Give GitHub tokens only the permissions their documents list, for only the repositories needed.
- Configure PostgreSQL encryption, backups, retention and access control before storing sensitive PRDs.
- Keep dependencies up to date. Dependabot proposes updates monthly; security fixes should not wait for that.
- The current sign-in identifies one trusted team, not individuals. Do not expose a deployment to people outside that team.

## What to look for

Reports are especially welcome about: bypassing an approval gate, making unverified evidence count as verified, writing outside the allowed folder or repositories, leaking a token, and cross-site request or scripting issues in the workspace.
