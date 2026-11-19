"""Disposable, deterministic approval used only by the PostgreSQL/Actions integration test."""
import json
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

from backend.orchestration.approved_playwright import ApprovalInput, approve_case, execution_contract, read_case
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import RequirementDecision, ReviewRequest
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios

PRD = "## Acceptance criteria\n- Cancelling a pending order keeps its status Cancelled after refresh."


def fixture(repo, sha, *, mismatch=False):
    run_id = uuid5(NAMESPACE_URL, f"{repo}/{sha}/approved-playwright")
    decisions = [RequirementDecision(requirement_id="REQ-001", decision="approved")]
    plan = plan_scenarios(ScenarioPlanRequest(review=ReviewRequest(analysis=analyze_prd(PRD), decisions=decisions)))
    scenario = plan.scenarios[1 if mismatch else 0]
    payload = ApprovalInput(revision=sha,preview_file="demo/index.html",test_id="status",expected_text="Pending" if mismatch else "Cancelled",
        interactions=[{"action":"text","test_id":"status","expected_text":"Pending"},
                      {"action":"click","test_id":"cancel"}, {"action":"reload"}])
    snapshot = {**payload.model_dump(exclude_defaults=True), "scenario_id":scenario.scenario_id,"requirement_id":scenario.requirement_id,
                "requirement":scenario.requirement,"objective":scenario.objective,"repository":repo.lower(),
                "run_id":str(run_id),"framework":"playwright"}
    return run_id, decisions, payload, snapshot


def prepare(repo, sha):
    import psycopg
    import os
    from fastapi import HTTPException
    from backend.orchestration.checkpoints import setup_checkpoints
    from backend.orchestration.service import start_run, decide
    from backend.orchestration.review_service import save_review
    from backend.orchestration.state import StartRun, Approval
    with psycopg.connect(os.environ["ORCHESTRATION_DATABASE_URL"]) as conn:
        for migration in sorted(Path("backend/orchestration/migrations").glob("*.sql")):
            conn.execute(migration.read_text())
    setup_checkpoints()
    run, decisions, payload, snapshot = fixture(repo,sha)
    owner = "trusted-team"
    with patch("backend.orchestration.service.uuid4", return_value=run):
        start_run(StartRun(prd=PRD, repository=repo), owner)
    save_review(run, owner, decisions)
    decide(run, Approval(approved=True), owner)
    scenario = snapshot["scenario_id"]
    for _ in range(2):
        approve_case(run, owner, scenario, payload)
    for action, expected in [
        (lambda: read_case(run, "foreign", scenario, sha), 404),
        (lambda: read_case(run, owner, scenario, "0"*40), 404),
        (lambda: approve_case(run, owner, scenario, payload.model_copy(update={"expected_text":"changed"})),409),
    ]:
        try:
            action()
        except HTTPException as error:
            assert error.status_code == expected
        else:
            raise AssertionError("Approval boundary failed")
    contract = read_case(run,owner,scenario,sha)
    assert contract == execution_contract(run,snapshot)
    Path("approved-contract.json").write_text(json.dumps(contract))
    # Reordering even the same steps requires a new approval.
    try:
        approve_case(run, owner, scenario, payload.model_copy(update={"interactions":list(reversed(payload.interactions))}))
    except HTTPException as error:
        assert error.status_code == 409
    else:
        raise AssertionError("Changed step order reused approval")
    _, _, mismatch, other = fixture(repo, sha, mismatch=True)
    approve_case(run,owner,other["scenario_id"],mismatch)
    failed_contract = read_case(run,owner,other["scenario_id"],sha)
    Path("mismatch-contract.json").write_text(json.dumps(failed_contract))


if __name__ == "__main__":
    import os
    prepare(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"])
