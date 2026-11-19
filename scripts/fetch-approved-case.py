"""Retrieve a stored contract from the operator-configured same-team API."""
import os
from pathlib import Path
from urllib.parse import quote
from uuid import UUID
import httpx

root = httpx.URL(os.environ["APPROVAL_API_ORIGIN"])
if root.scheme != "https" or root.userinfo or root.path != "/" or root.query or root.fragment:
    raise SystemExit("Configure an HTTPS approval API origin")
run = UUID(os.environ["APPROVAL_RUN"])
scenario = os.environ["APPROVAL_SCENARIO"]
import re
if not re.fullmatch(r"REQ-[0-9]{3,}-(POSITIVE|NEGATIVE|EDGE_CASE)", scenario):
    raise SystemExit("Invalid planned scenario ID")
url = str(root).rstrip("/") + f"/api/orchestration/runs/{run}/playwright/{quote(scenario)}/approved/" + os.environ["GITHUB_SHA"]
with httpx.Client(follow_redirects=False, trust_env=False, timeout=10) as client:
    response = client.get(url, headers={"Authorization":"Bearer " + os.environ["RUNNER_READ_TOKEN"]})
    response.raise_for_status()
    data = response.json()
if data["scenario"]["run_id"] != str(run) or data["scenario"]["scenario_id"] != scenario:
    raise SystemExit("Unexpected approval response")
Path("approved-contract.json").write_bytes(response.content)
