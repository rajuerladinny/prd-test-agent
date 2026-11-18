"""Parse untrusted runner result JSON without granting verified execution status."""
import json
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class ArtifactCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str = Field(min_length=1, max_length=128)
    requirement_id: str = Field(min_length=1, max_length=128)
    status: str = Field(pattern=r"^(passed|failed|skipped|blocked)$")


class ArtifactParseReport(BaseModel):
    parsed_cases: int
    passed_candidates: int
    failed_candidates: int
    skipped_candidates: int
    blocked_candidates: int
    verified_results: bool = False
    verified_coverage_pct: int = 0
    warnings: list[str]


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def parse_untrusted_results(raw: bytes, allowed_scenarios: dict[str, str]) -> ArtifactParseReport:
    if len(raw) > 1024 * 1024:
        raise ValueError("Result artifact exceeds 1 MiB limit")
    try:
        payload = json.loads(raw, object_pairs_hook=unique_fields)
    except (ValueError, UnicodeDecodeError, RecursionError) as exc:
        raise ValueError("Result artifact is not valid JSON") from exc
    if not isinstance(payload, dict) or set(payload) != {"results"} or not isinstance(payload["results"], list):
        raise ValueError("Expected a results array and no extra fields")
    if len(payload["results"]) > 5000:
        raise ValueError("Too many result entries")
    seen: set[str] = set()
    counts = {"passed": 0, "failed": 0, "skipped": 0, "blocked": 0}
    for item in payload["results"]:
        try:
            row = ArtifactCase.model_validate(item)
        except ValidationError as exc:
            raise ValueError("Malformed result entry") from exc
        if row.scenario_id in seen:
            raise ValueError("Duplicate scenario result")
        seen.add(row.scenario_id)
        if allowed_scenarios.get(row.scenario_id) != row.requirement_id:
            raise ValueError("Unknown or mismatched scenario result")
        counts[row.status] += 1
    return ArtifactParseReport(
        parsed_cases=len(seen), passed_candidates=counts["passed"],
        failed_candidates=counts["failed"], skipped_candidates=counts["skipped"],
        blocked_candidates=counts["blocked"],
        warnings=["Parsed JSON is untrusted until GitHub artifact provenance, checksum, and runner identity are independently verified."])
