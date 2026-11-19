"""Build a deterministic two-case browser batch from approved fixture snapshots."""
import json
import os
from pathlib import Path

from backend.orchestration.verified_artifact import evidence_prefix
from scripts.approved_case_fixture import fixture

run_id, _, _, snapshot = fixture(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"])
passing = {**snapshot, "interactions": [
    {"action": "text", "test_id": "status", "expected_text": "Pending"},
    {"action": "click", "test_id": "cancel"},
    {"action": "text", "test_id": "status", "expected_text": "Cancelled"},
    {"action": "reload"},
], "expected_text": "Cancelled"}
failing = {**snapshot, "scenario_id": "REQ-001-NEGATIVE",
           "interactions": [], "expected_text": "This text must not exist"}
scenarios = [passing, failing]
Path("approved-batch-contract.json").write_text(json.dumps({
    "scenarios": scenarios, "artifact_prefix": evidence_prefix(run_id, "playwright", scenarios)
}))
