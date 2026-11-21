"""Persist real approvals for the framework execution regression."""
import json
import os
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

from backend.orchestration.approved_playwright import ApprovalInput, approve_case, read_framework_batch_for_runner
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import RequirementDecision, ReviewRequest
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.verified_artifact import evidence_prefix

PRD = "## Acceptance criteria\n- Cancelling a pending order keeps its status after refreshing."


def fixture(repo, sha, framework):
    run_id = uuid5(NAMESPACE_URL, f"{repo}/{sha}/approved-{framework}")
    decisions = [RequirementDecision(requirement_id="REQ-001",decision="approved")]
    plan = plan_scenarios(ScenarioPlanRequest(review=ReviewRequest(analysis=analyze_prd(PRD),decisions=decisions)))
    rows, approvals = [], []
    for i, case in enumerate(plan.scenarios):
        payload = ApprovalInput(revision=sha,preview_file="demo/index.html",test_id="status",
            expected_text="Cancelled" if i == 0 else "Pending" if i == 1 else "Incorrect expectation",
            interactions=[{"action":"text","test_id":"status","expected_text":"Pending"},
                          {"action":"click","test_id":"cancel"}, {"action":"reload"}] if i==0 else [])
        snapshot = {**payload.model_dump(), "scenario_id":case.scenario_id,"requirement_id":case.requirement_id,
                    "requirement":case.requirement,"objective":case.objective,"repository":repo.lower(),
                    "run_id":str(run_id),"framework":framework}
        rows.append(snapshot)
        approvals.append(payload)
    return run_id, decisions, approvals, {"scenarios":rows,"artifact_prefix":evidence_prefix(run_id,framework,rows)}


def prepare(repo, sha, framework):
    from fastapi import HTTPException
    from backend.orchestration.service import start_run, decide
    from backend.orchestration.review_service import save_review
    from backend.orchestration.state import StartRun, Approval
    run, decisions, approvals, expected = fixture(repo,sha,framework)
    with patch("backend.orchestration.service.uuid4", return_value=run):
        start_run(StartRun(prd=PRD,repository=repo,framework=framework),"trusted-team")
    save_review(run,"trusted-team",decisions)
    decide(run,Approval(approved=True),"trusted-team")
    ids = [s["scenario_id"] for s in expected["scenarios"]]
    for scenario, payload in zip(ids,approvals,strict=True):
        approve_case(run,"trusted-team",scenario,payload,framework=framework)
        approve_case(run,"trusted-team",scenario,payload,framework=framework)
    saved = read_framework_batch_for_runner(run,ids,sha,framework)
    assert saved == expected
    for selected, owner, status in [(framework,"foreign",404),("selenium" if framework=="cypress" else "cypress",None,404)]:
        try:
            read_framework_batch_for_runner(run,ids,sha,selected,owner=owner)
        except HTTPException as error:
            assert error.status_code == status
        else:
            raise AssertionError("Batch ownership or framework boundary failed")
    Path("approved-framework-contract.json").write_text(json.dumps(saved))


if __name__ == "__main__":
    prepare(os.environ["GITHUB_REPOSITORY"],os.environ["GITHUB_SHA"],os.environ["APPROVAL_FRAMEWORK"])
