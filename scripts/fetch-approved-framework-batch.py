"""Safely fetch an approved Cypress/Selenium batch using the runner credential."""
import os
import sys
from pathlib import Path
from uuid import UUID

import httpx

from scripts.approved_framework_contract import validate_batch

framework = os.environ["APPROVAL_FRAMEWORK"]
if framework not in ("cypress", "selenium"):
    raise SystemExit("Only Cypress or Selenium is supported by this runner")
run_id = str(UUID(os.environ["APPROVAL_RUN"]))
ids = [value.strip() for value in os.environ["APPROVAL_SCENARIOS"].split(",")]
if not 1 <= len(ids) <= 10 or len(set(ids)) != len(ids) or any(\n    not __import__("re").fullmatch(r"REQ-[0-9]{3,}-(POSITIVE|NEGATIVE|EDGE_CASE)", item) for item in ids\n):
    raise SystemExit("Expected 1–10 unique scenario IDs")
revision = os.environ["GITHUB_SHA"]
root = httpx.URL(os.environ["APPROVAL_API_ORIGIN"])
if root.scheme != "https" or root.userinfo or root.path != "/" or root.query or root.fragment:
    raise SystemExit("Configure an HTTPS approval API origin without credentials or path")
origin = str(root).rstrip("/")
with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as client:
    response = client.post(
        f"{origin}/api/orchestration/runs/{run_id}/{framework}/approved-batch/{revision}",
        json={"scenario_ids": ids},
        headers={"Authorization": "Bearer " + os.environ["RUNNER_READ_TOKEN"]},
    )
    response.raise_for_status()
    contract = response.json()
validate_batch(contract, framework=framework, repository=os.environ["GITHUB_REPOSITORY"], revision=revision)
if [row["scenario_id"] for row in contract["scenarios"]] != ids:
    raise SystemExit("Returned approved batch does not match requested order")
Path("approved-contract.json").write_text(__import__("json").dumps(contract))
