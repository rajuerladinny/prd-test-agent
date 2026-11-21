"""Live transport regression fixture; never use this producer as a customer trust pin."""
import asyncio
import json
import os
import sys
from pathlib import Path
from uuid import UUID

import httpx

from backend.orchestration.verified_artifact import EvidenceSelection, Producer, evidence_prefix, verified_artifact

RUN = UUID("32b825b4-49b7-43fe-bc6a-5542bc15f4e5")
SCENARIOS = [{"scenario_id": "demo-cancel", "requirement_id": "AC-1"},
             {"scenario_id": "demo-dispatch", "requirement_id": "AC-2"}]
PREFIX = evidence_prefix(RUN, "playwright", SCENARIOS)


def pack():
    files = list(Path("results").glob("*/results.json"))
    if len(files) != 1:
        raise RuntimeError("Expected exactly one demo run")
    rows = json.loads(files[0].read_bytes())
    if [row["id"] for row in rows] != ["AC-1","AC-2"] or any(row["status"] != "Passed" for row in rows):
        raise RuntimeError("Demo tests did not pass")
    payload = {"results":[dict(spec, status=row["status"].lower()) for spec,row in zip(SCENARIOS,rows,strict=True)]}
    Path("evidence-fixture").mkdir()
    Path("evidence-fixture/results.json").write_text(json.dumps(payload))
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"name={PREFIX}-a{os.environ['GITHUB_RUN_ATTEMPT']}",file=output)


async def verify():
    repo, sha, token = (os.environ[k] for k in ["GITHUB_REPOSITORY","PRODUCER_SHA","GH_TOKEN"])
    base = f"https://api.github.com/repos/{repo}/actions"
    headers = {"Authorization":"Bearer "+token}
    async with httpx.AsyncClient(timeout=10,trust_env=False) as client:
        last_seen = "no matching producer workflow run"
        for _ in range(180):
            reply = await client.get(base+"/runs",params={"head_sha":sha,"event":"push"},headers=headers)
            reply.raise_for_status()
            runs = [r for r in reply.json()["workflow_runs"] if r["path"] == ".github/workflows/evidence-fixture.yml" and r["head_branch"]==os.environ["PRODUCER_BRANCH"]]
            if runs:
                last_seen = "run {} status={} conclusion={}".format(runs[0]["id"], runs[0]["status"], runs[0].get("conclusion"))
            if runs and runs[0]["status"]=="completed":
                break
            await asyncio.sleep(4)
        else:
            raise RuntimeError(f"Fixture producer did not complete: {last_seen}")
        run = runs[0]
        # The GitHub run listing can lag its single-run endpoint; use the
        # authoritative run endpoint for the provenance checks below.
        detail = await client.get(base + f"/runs/{run['id']}", headers=headers)
        detail.raise_for_status()
        run = detail.json()
        print("Producer identity:", json.dumps({
            "id": run.get("id"), "workflow_id": run.get("workflow_id"),
            "head_sha": run.get("head_sha"), "event": run.get("event"),
            "status": run.get("status"), "conclusion": run.get("conclusion"),
            "repository": (run.get("repository") or {}).get("full_name"),
            "head_repository": (run.get("head_repository") or {}).get("full_name"),
        }), flush=True)
        if run["conclusion"] != "success":
            raise RuntimeError(f"Fixture producer failed: {last_seen}")
        listing = await client.get(base+f"/runs/{run['id']}/artifacts", headers=headers)
        listing.raise_for_status()
        artifacts = listing.json()["artifacts"]
        artifact, = [a for a in artifacts if a["name"] == f"{PREFIX}-a{run['run_attempt']}"]
        result = await verified_artifact(client,Producer(repository=repo,revision=sha,workflow_id=run["workflow_id"]),
            token,RUN,EvidenceSelection(workflow_run_id=run["id"],artifact_id=artifact["id"],framework="playwright"),SCENARIOS)
        if result.producer_reported_outcomes != dict(passed=2,failed=0,blocked=0,skipped=0) or result.generated_test_execution_verified:
            raise RuntimeError("Unexpected fixture evidence")
        print("Authenticated demo artifact", result.artifact_id, result.archive_digest, result.producer_reported_outcomes)
        from scripts.approved_case_fixture import fixture
        approved_run, _, _, snapshot = fixture(repo, sha)
        approved_prefix = evidence_prefix(approved_run, "playwright", [snapshot])
        approved, = [a for a in artifacts if a["name"] == f"{approved_prefix}-a{run['run_attempt']}"]
        checked = await verified_artifact(client, Producer(repository=repo,revision=sha,workflow_id=run["workflow_id"]),
            token,approved_run,EvidenceSelection(workflow_run_id=run["id"],artifact_id=approved["id"],framework="playwright"),[snapshot])
        if checked.producer_reported_outcomes != dict(passed=1,failed=0,blocked=0,skipped=0):
            raise RuntimeError("Unexpected approved scenario result")
        print("Verified independently downloaded approved-case artifact", checked.artifact_id, checked.archive_digest)

        from scripts.approved_framework_fixture import fixture as framework_fixture
        for framework in ("cypress", "selenium"):
            batch_run, _, _, contract = framework_fixture(repo,sha,framework)
            artifact, = [a for a in artifacts if a["name"] == f"{contract['artifact_prefix']}-a{run['run_attempt']}"]
            report = await verified_artifact(client,Producer(repository=repo,revision=sha,workflow_id=run["workflow_id"]),
                token,batch_run,EvidenceSelection(workflow_run_id=run["id"],artifact_id=artifact["id"],framework=framework),
                contract["scenarios"])
            if report.producer_reported_outcomes != dict(passed=2,failed=1,blocked=0,skipped=0):
                raise RuntimeError("Unexpected framework evidence")
            print("Authenticated",framework,"batch",report.artifact_id,report.archive_digest,report.producer_reported_outcomes)



if __name__ == "__main__":
    if sys.argv[1] == "pack":
        pack()
    else:
        asyncio.run(verify())

