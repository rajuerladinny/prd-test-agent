# PRD test agent — first Playwright slice
Requires Node 24 and npm. From this folder:

    npm install
    npx playwright install chromium
    npm start

Open http://127.0.0.1:4173 and choose **Load demo**. Review both scenarios, check each approval box and download the plan. Run it with:

    npm test -- examples/feature.md /path/to/plan.json

Running npm test alone uses the included reviewed demo plan. The runner starts the bundled order page unless TARGET_URL is set. Each scenario gets an isolated browser context. Results live under results/run-*/ with generated TypeScript specs, report.md, results.json, and screenshots when available. The CLI exits nonzero for any unresolved requirement, runner error or failed assertion.

## Try your own requirements
Save a Markdown PRD with unique single-line bullets under a “## Acceptance criteria” heading. Upload this file and supply feature paths and data-testid values. Draft plan creates one editable scenario per bullet. Without model credentials the step lists start empty. For assisted drafting, set OPENAI_API_KEY and OPENAI_MODEL in the server environment before starting. Clicking Draft plan then sends the acceptance criteria and supplied UI context to OpenAI. Verify the proposed steps before approving.

The editor accepts JSON step arrays, for example:
```json
[["open","/orders/123"],["click","cancel"],["reload"],["text","status","Cancelled"]]
```
Supported actions are open, click, reload, exact visible text assertion, and hidden assertion. Locators use data-testid. Set TARGET_URL to a running feature preview you control. The preview must supply repeatable test data. The review server is local and intended for one reviewer.

## Verify the demo
Run node --test scripts/core.test.mjs for the unit checks. For the browser regression exercise, remove the sessionStorage.setItem line in demo/index.html and run npm test. AC-1 should fail after refresh and AC-2 should pass. Restore the line and rerun. CHROMIUM_PATH can optionally point to an existing Chromium executable.

## GitHub Actions
The included pull_request workflow runs the bundled example against the checked-out merge candidate and uploads evidence. To use your own project, update the workflow's npm test arguments to point to your committed PRD and reviewed plan, start your app or set TARGET_URL to a preview of the same revision. Add playwright as a required status check in the target branch rules if it should gate merging. GitHub App installation, chat, PR writeback, approvals and merge automation are future work.

## Choose a test framework

Choose Playwright, Cypress, or Selenium in the review screen. The downloaded plan saves that selection, and npm test uses it for each approved criterion. Existing plans default to Playwright. To run the same plan on a different engine, set TEST_FRAMEWORK to playwright, cypress, or selenium.

For Cypress, install its browser bundle with npx cypress install if needed. Selenium uses Chrome and a matching driver (on PATH or resolved by Selenium Manager). Playwright uses its installed Chromium. All three write generated TypeScript, JSON results and a Markdown report in the run directory. Each CI matrix job tests the deliberately broken demo and the restored feature, then uploads its own evidence.
