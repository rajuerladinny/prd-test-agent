# Milestone 10 — Multiple approved assertions

This incremental milestone extends the M9 single-scenario Playwright runner to verify up to ten **human-approved visible-text assertions** in one browser session. It does **not** yet execute multiple scenarios or support arbitrary generated scripts.

`PUT /api/orchestration/runs/{run_id}/playwright/{scenario_id}/approval` retains required `revision`, `preview_file`, `test_id`, and `expected_text` fields for backward compatibility. The optional `additional_assertions` array accepts up to nine objects, each with `test_id` and `expected_text`. All assertions are strictly validated and persisted in the immutable revision-bound snapshot. Changing the list after approval is rejected by the existing conflict gate.

The runner executes the original assertion first, followed by additional assertions, in the same isolated Playwright page. Any failure produces a failed scenario result, never a passing result. The evidence prefix binds the entire approved snapshot, including the additional assertions.

Remaining: support multiple independently approved scenarios per run, safe action sequences, richer evidence and per-assertion diagnostics. Run CI and the live artifact fixture before merging.
