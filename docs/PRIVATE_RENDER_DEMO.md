# Private Render demo deployment

> **Note:** `render.yaml` now deploys the **public, read-only demo** (`PUBLIC_DEMO=true`). To run this password-protected private demo instead, set `PUBLIC_DEMO=false` and `PRIVATE_DEMO_AUTH=true` on the service and add the credentials below. The two modes cannot be enabled together.

This branch adds an opt-in HTTP Basic authentication gate for the React UI and all API endpoints except the minimal `/health` probe. No password is committed to Git.

## Deploy

1. Merge this PR after CI succeeds. In Render, create a **Blueprint** from the private GitHub repository using `render.yaml`. You must authorize Render to access the private repository.
2. Set `DEMO_USERNAME` to your chosen username and `DEMO_PASSWORD` to a long, unique randomly generated password in Render's secret environment settings. Do not share either in issues, logs, or chat.
3. Set `REVIEW_ORIGIN` to the exact HTTPS Render service origin, for example `https://your-service.onrender.com` (no trailing slash). Set it after Render assigns the hostname, then redeploy.
4. Visit the HTTPS URL. The browser will prompt for the username and password. Test that a private route returns 401 without credentials and that `/health` returns only `{"status":"ok"}`.
5. Leave `ENABLE_ORCHESTRATION=false` for the demo until its separate owner token, runner token, database, and access model are configured. The drafting API needs a model API key to generate AI-assisted steps; without it, that feature will not work.

**Security boundaries:** HTTP Basic sends credentials with each request, so HTTPS is mandatory. This is a single-owner demo gate, not a multi-user identity system; it has no password reset, session management, or account-level audit trail. Rotate the password if it is exposed. Render Free may sleep and have cold starts; confirm current plan eligibility in Render. Do not upload sensitive PRDs or grant access to private source repositories without additional security review.

**GitHub Actions cost:** The Render deployment does not require running a GitHub-hosted browser-test job. Deployments on Render are subject to Render's own plan limits and billing.
