# M12 connected private workspace

The React Saved workspace uses the private demo's HTTP Basic sign-in. The server maps that authenticated single-team user to the existing owner identity. Service and GitHub tokens stay on the server. Browser mutations require the exact configured REVIEW_ORIGIN. The separate runner credential can access only its existing export routes and continues to pass through require_runner.

## Configure

Configure PRIVATE_DEMO_AUTH=true, DEMO_USERNAME, DEMO_PASSWORD, REVIEW_ORIGIN, ENABLE_ORCHESTRATION=true and ORCHESTRATION_DATABASE_URL on the private service. Run python -m backend.setup_workspace once against that PostgreSQL database before enabling workspace traffic. All migrations, including saved evidence reports, are applied transactionally; LangGraph checkpoint setup is repeatable. Use an isolated database to rehearse changes.

Configure a separate ORCHESTRATION_RUNNER_READ_TOKEN for the GitHub runner and the existing EVIDENCE_REPOSITORY, EVIDENCE_WORKFLOW_ID, EVIDENCE_REVISION_SHA and GITHUB_ACTIONS_READ_TOKEN settings for report verification. The default Render Blueprint still leaves orchestration disabled until these dependencies are configured. OPENAI_API_KEY and OPENAI_MODEL remain optional settings for AI-assisted quick drafts. Saved requirement analysis and scenario planning use the existing deterministic workflow.

## Use

1. Choose Saved workspace. Upload a Markdown PRD and select the repository and framework.
2. Analyze and save the run. Review every requirement and save the decisions. Resolve ambiguity questions in a new PRD/run before approving the run.
3. Approve the run to lock its requirement review. Fill the commit, HTML preview file, ordered interactions and expected visible text for a planned scenario. Save its immutable approval.
4. Open the execution workflow. Dispatch the single selected scenario at the approved commit using the runner environment settings. This UI currently leaves dispatch in GitHub.
5. Enter the GitHub Actions run ID and artifact ID under that approval. The server reconstructs the saved approval and performs authenticated artifact verification before saving a receipt. Download the report or reopen the run to see it again.

Recent runs, approvals and evidence reports are restricted to the authenticated owner. Refreshing the page restores the recent-run list. Select a recent run or enter its UUID to resume it. A saved artifact proves only the scenarios that artifact actually contains. The report shows artifact integrity, scenario execution status and the existing whole-plan coverage field separately.

The deployed demo remains a single-team service. User-specific GitHub App authorization, arbitrary application previews, automatic workflow dispatch and multi-user access are further milestones. Connect Render and configure runtime secrets to publish a live URL.
