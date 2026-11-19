"""Retrieve a complete immutable batch using the runner-only API."""
import json
import os
import re
from pathlib import Path
from uuid import UUID

import httpx

root = httpx.URL(os.environ["APPROVAL_API_ORIGIN"])
if root.scheme != "https" or root.userinfo or root.path != "/" or root.query or root.fragment:
    raise SystemExit("Configure an HTTPS approval API origin")
run = UUID(os.environ["APPROVAL_RUN"])
ids = os.environ["APPROVAL_SCENARIOS"].split(",")
if not 1 <= len(ids) <= 10 or len(set(ids)) != len(ids) or any(
    not re.fullmatch(r"REQ-[0-9]{3,}-(POSITIVE|NEGATIVE|EDGE_CASE)", item) for item in ids
):
    raise SystemExit("Select 1-10 distinct planned scenario IDs")
sha = os.environ["GITHUB_SHA"]
if not re.fullmatch(r"[0-9a-f]{40}", sha):
    raise SystemExit("Invalid immutable checkout SHA")
url = str(root).rstrip("/") + f"/api/orchestration/runs/{run}/playwright/approved-batch/{sha}"
with httpx.Client(follow_redirects=False, trust_env=False, timeout=10) as client:
    response = client.post(url, json={"scenario_ids": ids},
                           headers={"Authorization": "Bearer " + os.environ["RUNNER_READ_TOKEN"]})
    response.raise_for_status()
    data = response.json()
if [s.get("scenario_id") for s in data["scenarios"]] != ids or any(
    s.get("run_id") != str(run) or s.get("revision") != sha for s in data["scenarios"]
):
    raise SystemExit("Unexpected approval batch response")
Path("approved-contract.json").write_text(json.dumps(data))
