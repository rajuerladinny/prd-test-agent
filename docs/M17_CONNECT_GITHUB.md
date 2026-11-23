# M17: Connect GitHub (GitHub App)

Teams connect their own repositories by installing the PRD Test Agent GitHub App and
choosing which repositories it may see. Nobody pastes a personal access token. When a
run is approved, the agent adds one test file per approved scenario to that repository
as a **draft pull request**, together with the requirement review and any verified
evidence. Nothing is ever merged automatically.

## What a user does

1. Open **Saved workspace** and click **Connect GitHub**.
2. On GitHub, install the app on their account or organisation and pick the repositories.
3. GitHub asks them to authorize the app once. This proves they really can access the
   installation (see "Why two steps").
4. Back in the workspace, the connected repositories are listed. When starting a run, paste
   the repository link (`https://github.com/owner/repo`) or pick it from the list.
5. Review requirements, approve scenarios, then **Publish to GitHub** opens a draft pull
   request with the test files under `qa/prd-test-agent/<run id>/tests/`.

They can change the selected repositories or uninstall the app on GitHub at any time.
**Disconnect** in the workspace stops this deployment using that installation.

## Register the app (once per deployment)

GitHub → **Settings → Developer settings → GitHub Apps → New GitHub App**:

| Field | Value |
|---|---|
| Homepage URL | Your deployment, e.g. `https://prd-agent.example.com` |
| Callback URL | `https://prd-agent.example.com/api/orchestration/github/callback` |
| Setup URL | `https://prd-agent.example.com/api/orchestration/github/setup`, with **Redirect on update** ticked |
| Request user authorization (OAuth) during installation | **Off** (the app asks separately, after checking the state) |
| Webhook | **Off** (untick Active) |
| Repository permissions | Contents: **Read and write** · Pull requests: **Read and write** · Metadata: Read |
| Where can this app be installed | "Any account" to let other teams connect, or "Only on this account" for your own repositories |

Then generate a **client secret** and a **private key** (.pem).

## Server settings

| Variable | Value |
|---|---|
| `ENABLE_GITHUB_APP` | `true` |
| `GITHUB_APP_ID` | The numeric App ID |
| `GITHUB_APP_SLUG` | The app's URL name, as in `github.com/apps/<slug>` |
| `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET` | From the app page |
| `GITHUB_APP_PRIVATE_KEY` | The whole .pem file. A single line with `\n` in place of line breaks also works. |
| `GITHUB_APP_HOMEPAGE` | The same HTTPS origin as the Homepage URL |
| `GITHUB_APP_STATE_SECRET` | Optional. Signs connection links; defaults to a value derived from the client secret. |

Connect GitHub needs the saved workspace (`ENABLE_ORCHESTRATION`, PostgreSQL) and browser
sign-in (`PRIVATE_DEMO_AUTH`), because GitHub sends the person back to a signed-in page.
The workspace tables (including migration 006) are created automatically when the server starts; set `WORKSPACE_AUTO_SETUP=false` to run `python -m backend.setup_workspace` yourself instead. `GET /ready` lists any
missing setting by name.

`WRITEBACK_GITHUB_TOKEN` and `WRITEBACK_REPOSITORIES` keep working for repositories that are
not connected through the app.

## Why two steps

GitHub returns to the Setup URL with an `installation_id` in the address. Anyone can type
such an address, so it proves nothing on its own. The server therefore:

1. Checks a signed, single-use, 10-minute `state` it issued to this signed-in team.
2. Sends the person to GitHub to authorize the app, with a second single-use state bound to
   that `installation_id`.
3. Exchanges the returned code for a short-lived user token, asks GitHub which installations
   **this person** can access, and binds the installation only if it is on that list.
4. Discards the user token. It is never stored or logged.

## Tokens

Every GitHub call uses an installation token minted for that call:

- narrowed to **one repository**;
- with only the permissions the step needs (read code: `contents:read`; open the pull
  request: `contents:write` + `pull_requests:write`);
- valid for at most an hour, never stored, never sent to the browser.

If GitHub refuses (the app was uninstalled or the repository removed), the installation is
marked disconnected and the user is told to connect again.

## Test files in the pull request

Each approved scenario becomes a standard test file for the run's framework:

| Framework | File | Runs with |
|---|---|---|
| Playwright | `<scenario>.spec.ts` | `@playwright/test`, with `baseURL` set in `playwright.config.ts` |
| Cypress | `<scenario>.cy.ts` | Cypress, with `baseUrl` in `cypress.config.ts` |
| Selenium | `<scenario>.selenium.test.mjs` | `BASE_URL=... node --test`, with `selenium-webdriver` |

The steps are exactly the approved ones: open the page, click, reload and visible-text
checks by `data-testid`. Approved values are written as JSON string literals, and
requirement text only ever appears inside a one-line comment, so nothing from a PRD can
become code. The files are part of the bundle digest, so approving the pull request
approves these exact files.

## Tests

```sh
python -m unittest backend.test_github_app backend.test_spec_files backend.test_writeback
```
