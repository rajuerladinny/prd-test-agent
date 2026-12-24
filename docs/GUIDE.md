# PRD Test Agent: detailed usage guide

This guide holds the step-by-step instructions that used to be in the README. For an overview, start with the [README](../README.md).

Requires Node 24, npm, and Python 3.12. From this folder:

    python -m pip install -r backend/requirements.txt
    npm install
    npx playwright install chromium
    npm start

Open http://127.0.0.1:4173 and choose **Try it with a sample PRD**. Approve each test and download the plan. Run it with:

    npm test -- examples/home-insurance.md /path/to/plan.json

Running npm test alone uses the included reviewed demo plan. The runner starts the bundled order page unless TARGET_URL is set. Each scenario gets an isolated browser context. Results live under results/run-*/ with generated TypeScript specs, report.md, results.json, and screenshots when available. The CLI exits nonzero for any unresolved requirement, runner error or failed assertion.

## Try your own requirements
Save a Markdown PRD with unique single-line bullets under a “## Acceptance criteria” heading. Upload this file and supply feature paths and data-testid values. Draft plan creates one editable scenario per bullet. Without model credentials the step lists start empty. For assisted drafting, set OPENAI_API_KEY and OPENAI_MODEL in the server environment before starting. Clicking Draft plan then sends the acceptance criteria and supplied UI context to OpenAI. Verify the proposed steps before approving.

Each test is shown as plain sentences. Choose **Edit steps** to add, change, reorder or remove steps, then approve it. Search the scenario list or filter it by review status. Editing steps clears the approval. The Advanced JSON view still accepts step arrays, for example:
```json
[["open","/quote.html"],["fill","postcode","AB10 1AA"],["select","bedrooms","3"],["check","confirm"],["click","get-quote"],["text","price","£186.00"]]
```

| Step | Values | What it does |
|---|---|---|
| `open` | path | Opens a page on the same site |
| `click` | test ID | Clicks an element |
| `fill` | test ID, value | Replaces the text in a field. Dates use `2027-01-31` |
| `select` | test ID, option label | Chooses an option by the label people see |
| `check` | test ID | Ticks a checkbox or radio |
| `reload` | none | Refreshes the page |
| `text` | test ID, text | Checks the exact visible text |
| `hidden` | test ID | Checks that an element is not shown. Also passes if it does not exist |

Every test starts with `open` and ends with `text` or `hidden`. Use made-up values only: they are saved as plain text. Locators use data-testid. Set TARGET_URL to a running feature preview you control. The preview must supply repeatable test data. The review server is local and intended for one reviewer.

## Draft a plan from a page

`npm run draft` turns a PRD and the page it describes into an unapproved `plan.json`. It runs on your computer and needs no server or database.

    export ANTHROPIC_API_KEY=...
    npm run draft -- qa/feature.md https://preview.example.com/quote
    npm run draft -- qa/feature.md saved-page.html --out qa/plan.json

| Option | What it does |
|---|---|
| `--dry-run` | Prints exactly what would be sent to the AI. Needs no key and costs nothing. |
| `--max-cost` | The most this run may spend, in dollars. Default `0.50`. |
| `--provider` | `anthropic` or `openai`. Needed only when both keys are set. |
| `--model` | The model to use. Required for OpenAI. |
| `--price` | `input,output` in dollars per million tokens. Needed for a model without a stored price, which includes every OpenAI model. Copy it from the provider's price page. |
| `--out`, `--force` | Where to write the plan, and whether to replace an existing one with its approvals. |

**What it reads.** It opens the page in Chromium and lists the elements with a `data-testid`, their labels and options, what is hidden at the start, and the visible text. It does not click, type or submit. Page scripts and typed-in values are never sent to the AI. Leaving scripts out also stops the AI from copying expected answers out of the code it is meant to check.

**What it checks.** Each draft may use only the step types above, test IDs and options that exist on the page, and expected text that the PRD or the page states. If a test says something is hidden, and it was hidden from the start, the test must first show it. A draft that breaks a rule gets one correction, then is left empty.

**Notes.** A test that cannot be drafted has no steps and a `note` with the reason. A test that proves only part of a requirement says so in its note, and the note is repeated in the report. Read it before you approve: the report still says "Passed" for a partial test.

**The spending limit.** Before each AI call, the command works out the most that call could cost and stops if that would pass the limit. A call that fails without reporting its use counts at its highest cost. The limit depends on the stored prices in `scripts/prices.json`, so check them against the provider's price page. A price you have negotiated, or a surcharge such as regional processing, needs `--price`.

**Approve and run.** Read each test in the plan and change `"approved"` to `true` for the ones you agree with. The command prints the line to run next. For an HTML file, use `--page`:

    npm test -- qa/feature.md qa/plan.json --page saved-page.html

**Limits**
- One page per run. Later screens of a multi-step form are not read.
- A page behind a sign-in needs a saved HTML file. Files that the page loads by a relative path are not included.
- Fields without a `data-testid` cannot be used.
- Messages that appear only after an action are not visible at the start. Unless the PRD gives their exact wording, tests for them are left empty or partial.
- Behind a company proxy, set `NODE_USE_ENV_PROXY=1` with your usual `HTTPS_PROXY`.

**Measure it on the demo.** `npm run measure:draft` drafts the insurance demo, runs the drafts unedited, and reports how many pass, how many are empty and which planted bugs they catch. It is the only command that runs unapproved tests, and it works only on the bundled PRD and page. It makes real AI calls, up to `--max-cost`.

To run it without a computer, save the key under **Settings > Secrets and variables > Actions** as `ANTHROPIC_API_KEY`. Then open **Actions > Measure AI drafts** and choose **Run workflow**. Each run spends at most $0.50. In a public repository, anyone can see the result, but not the key.

## Verify the demo
Run node --test scripts/core.test.mjs for the unit checks. For the browser regression exercise, remove the sessionStorage.setItem line in demo/index.html and run npm test. AC-1 should fail after refresh and AC-2 should pass. Restore the line and rerun. CHROMIUM_PATH can optionally point to an existing Chromium executable.

## GitHub Actions
The included pull_request workflow runs the bundled example against the checked-out merge candidate and uploads evidence. To use your own project, update the workflow's npm test arguments to point to your committed PRD and reviewed plan, start your app or set TARGET_URL to a preview of the same revision. Add playwright as a required status check in the target branch rules if it should gate merging. GitHub App installation, chat, PR writeback, approvals and merge automation are future work.

## Choose a test framework

Choose Playwright, Cypress, or Selenium in the review screen. The downloaded plan saves that selection, and npm test uses it for each approved criterion. Existing plans default to Playwright. To run the same plan on a different engine, set TEST_FRAMEWORK to playwright, cypress, or selenium.

For Cypress, install its browser bundle with npx cypress install if needed. Selenium uses Chrome and a matching driver (on PATH or resolved by Selenium Manager). Playwright uses its installed Chromium. All three write generated TypeScript, JSON results and a Markdown report in the run directory. Each CI matrix job tests the deliberately broken demo and the restored feature, then uploads its own evidence.

## Pilot on a team pull request

The repository root is a GitHub composite action. A team can check out its application, start the feature from that revision (or deploy it to a revision-specific preview), then invoke the action. The runner uses the framework saved in the reviewed plan. The job fails for a failed assertion, an unresolved requirement, a runner error, or invalid inputs. A completed run publishes a requirement status table to the job summary and uploads evidence even when a test fails.

A workflow step for a separate consumer repository looks like this. Replace AGENT_COMMIT_SHA with a reviewed full commit SHA from this repository. Use an Ubuntu 24.04 runner and set job permissions to contents: read. Place this step after checkout and preview startup.

```yaml
- uses: rajuerladinny/prd-test-agent@AGENT_COMMIT_SHA
  with:
    prd: qa/feature.md
    plan: qa/plan.json
    preview-url: ${{ steps.preview.outputs.url }}
```

The private agent repository must be available to the calling repository under GitHub Actions access settings. The pilot assumes an unauthenticated feature preview reachable by the runner and, for Selenium, Chrome and a compatible driver. The preview provider must bind the URL to the tested revision. The included Pilot integration workflow demonstrates this by serving the checked-out demo locally. Teams can require their pilot job in branch rules.

For a three-PR pilot, record test authoring minutes, edits to generated steps, defects caught, and final reviewer sign-off per PR. Use the normal review and merge controls in the pilot repository.

The review UI uses React 19, strict TypeScript, and Vite. Run npm start to build and serve it with the local drafting API. Run npm run build:ui for the standalone type check and production build.

## Backend and deployment

FastAPI serves the React build, the drafting endpoint, and GET /health. Python owns the review API. The Playwright, Cypress and Selenium runners remain in Node for GitHub Actions. Use a Python virtual environment for the server. Run python -m unittest backend.test_app to verify the API independently.

To build the deployable review service, run docker build -t prd-review . and docker run --rm -p 127.0.0.1:4173:4173 prd-review. Set REVIEW_ORIGIN to the exact browser origin when using a different address. Supply optional model credentials only to the runtime. This deployment is for a single trusted team behind access control. Tenant accounts and user-specific GitHub App authentication are pending.


For the responsive review workspace and visual editor behavior, see [M14 visual workspace](M14_VISUAL_WORKSPACE.md).
