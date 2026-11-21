"""Validate the immutable approved batch contract for any supported browser framework."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

FRAMEWORKS = frozenset({"playwright", "cypress", "selenium"})
SCENARIO_ID = re.compile(r"REQ-[0-9]{3,}-(POSITIVE|NEGATIVE|EDGE_CASE)\Z")
HTML_PATH = re.compile(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*(/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*)*\.html\Z")


def validate_batch(contract: dict, *, framework: str, repository: str, revision: str) -> list[dict]:
    if framework not in FRAMEWORKS:
        raise ValueError("Unsupported execution framework")
    scenarios = contract.get("scenarios")
    if not isinstance(scenarios, list) or not 1 <= len(scenarios) <= 10:
        raise ValueError("Expected 1–10 approved scenarios")
    ids = [row.get("scenario_id") for row in scenarios if isinstance(row, dict)]
    if len(ids) != len(scenarios) or len(set(ids)) != len(ids):
        raise ValueError("Duplicate or invalid scenario identities")
    run_id = scenarios[0].get("run_id")
    if not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9-]{36}", run_id):
        raise ValueError("Invalid run ID")
    for row in scenarios:
        if (not isinstance(row.get("scenario_id"), str) or not SCENARIO_ID.fullmatch(row["scenario_id"])
                or row.get("run_id") != run_id or row.get("framework") != framework
                or row.get("repository") != repository.lower() or row.get("revision") != revision
                or not isinstance(row.get("preview_file"), str)
                or not HTML_PATH.fullmatch(row["preview_file"])):
            raise ValueError("Scenario does not match approved checkout and framework")
    canonical = json.dumps(scenarios, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    if contract.get("artifact_prefix") != f"prd-results-{run_id}-{framework}-{digest}":
        raise ValueError("Approved batch evidence digest mismatch")
    return scenarios


def validate_from_file(path: str, framework: str, repository: str, revision: str):
    contract = json.loads(Path(path).read_text())
    validate_batch(contract, framework=framework, repository=repository, revision=revision)
    return contract
