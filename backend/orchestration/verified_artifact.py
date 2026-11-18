"""Read-only evidence ingestion from an operator-pinned GitHub Actions producer."""
import asyncio
import hashlib
import io
import json
import os
import re
import stat
import zipfile
import zlib
from typing import Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field

from .result_artifact_parser import parse_untrusted_results

ARCHIVE_LIMIT = 2 * 1024 * 1024
JSON_LIMIT = 1024 * 1024


class Producer(BaseModel):
    model_config = ConfigDict(frozen=True)
    repository: str = Field(pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*$")
    workflow_id: int = Field(gt=0)
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")

    @classmethod
    def configured(cls):
        return cls(repository=os.getenv("EVIDENCE_REPOSITORY", ""),
                   workflow_id=os.getenv("EVIDENCE_WORKFLOW_ID", ""),
                   revision=os.getenv("EVIDENCE_REVISION_SHA", ""))


class EvidenceSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    workflow_run_id: int = Field(gt=0)
    artifact_id: int = Field(gt=0)
    framework: Literal["playwright", "cypress", "selenium"]


class VerifiedArtifactReport(BaseModel):
    repository: str
    revision: str
    workflow_id: int
    workflow_run_id: int
    run_attempt: int
    artifact_id: int
    artifact_name: str
    archive_digest: str
    framework: str
    orchestration_run_id: UUID
    artifact_contents_verified: bool = True
    producer_reported_outcomes: dict[str, int]
    generated_test_execution_verified: bool = False
    verified_coverage_pct: int = 0


def evidence_prefix(run_id, framework, scenarios):
    # Bind these IDs to the actual approved requirements, including their text.
    canonical = json.dumps(scenarios, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    return f"prd-results-{run_id}-{framework}-{digest}"


def read_archive(data: bytes, digest: str) -> bytes:
    if len(data) > ARCHIVE_LIMIT or "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Artifact size or SHA-256 digest mismatch")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) != 1 or members[0].orig_filename != "results.json":
                raise ValueError("Expected exactly one root results.json")
            info = members[0]
            if (info.file_size > JSON_LIMIT or info.flag_bits & 1 or
                    stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG) or
                    info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise ValueError("Unsupported result archive entry")
            with archive.open(info) as entry:
                raw = entry.read(JSON_LIMIT + 1)
            if len(raw) != info.file_size or len(raw) > JSON_LIMIT:
                raise ValueError("Invalid result size")
            return raw
    except (zipfile.BadZipFile, EOFError, zlib.error, NotImplementedError) as exc:
        raise ValueError("Invalid result archive") from exc


async def verified_artifact(client, producer, token, run_id, selection, scenarios):
    if not token or not scenarios:
        raise ValueError("A configured producer and approved scenario plan are required")
    allowed = {s["scenario_id"]: s["requirement_id"] for s in scenarios}
    if len(allowed) != len(scenarios):
        raise ValueError("Ambiguous scenario mapping")
    root = f"https://api.github.com/repos/{producer.repository}/actions"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    async def metadata(path):
        response = await client.get(root + path, headers=headers, follow_redirects=False)
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError("Invalid GitHub metadata")
        return result

    async def run_attempt():
        run = await metadata(f"/runs/{selection.workflow_run_id}")
        for key in ("repository", "head_repository"):
            repo = run.get(key)
            if not isinstance(repo, dict) or str(repo.get("full_name")).lower() != producer.repository.lower():
                raise ValueError("Workflow repository mismatch")
        if (run.get("id") != selection.workflow_run_id or run.get("workflow_id") != producer.workflow_id
                or run.get("head_sha") != producer.revision or run.get("event") not in ("push", "workflow_dispatch")
                or run.get("status") != "completed" or run.get("conclusion") not in ("success", "failure")):
            raise ValueError("Unexpected workflow identity, revision, event or state")
        attempt = run.get("run_attempt")
        if type(attempt) is not int or attempt < 1:
            raise ValueError("Invalid workflow attempt")
        return attempt

    async with asyncio.timeout(45):
        attempt = await run_attempt()
        name = f"{evidence_prefix(run_id, selection.framework, scenarios)}-a{attempt}"
        path = f"/artifacts/{selection.artifact_id}"
        item = await metadata(path)
        binding = item.get("workflow_run")
        size = item.get("size_in_bytes")
        digest = item.get("digest")
        if (item.get("id") != selection.artifact_id or item.get("name") != name or
                item.get("expired") is not False or not isinstance(binding, dict) or
                binding.get("id") != selection.workflow_run_id or binding.get("head_sha") != producer.revision or
                type(size) is not int or not 0 < size <= ARCHIVE_LIMIT or not isinstance(digest, str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)):
            raise ValueError("Artifact identity, run binding, digest or size mismatch")
        redirect = await client.get(root + path + "/zip", headers=headers, follow_redirects=False)
        if redirect.status_code != 302:
            raise ValueError("Expected GitHub archive redirect")
        try:
            url = httpx.URL(redirect.headers.get("location", ""))
        except httpx.InvalidURL as exc:
            raise ValueError("Invalid GitHub artifact location") from exc
        if (url.scheme != "https" or url.port not in (None, 443) or url.userinfo or
                not url.host.endswith((".blob.core.windows.net", ".actions.githubusercontent.com"))):
            raise ValueError("Unexpected GitHub artifact storage origin")
        archive = bytearray()
        # This client has no default Authorization. Only api.github.com requests receive the token.
        async with client.stream("GET", url, headers={"Accept-Encoding": "identity"}, follow_redirects=False) as response:
            if response.status_code != 200 or response.headers.get("content-encoding", "identity") != "identity":
                raise ValueError("Artifact storage did not return an archive")
            async for chunk in response.aiter_bytes(chunk_size=65536):
                if len(archive) + len(chunk) > size:
                    raise ValueError("Archive exceeded declared size")
                archive.extend(chunk)
        if len(archive) != size:
            raise ValueError("Incomplete archive")
        parsed = parse_untrusted_results(read_archive(archive, digest), allowed)
        if parsed.parsed_cases != len(allowed):
            raise ValueError("Incomplete scenario mapping")
        if await run_attempt() != attempt:
            raise ValueError("Workflow attempt changed during verification")
    return VerifiedArtifactReport(repository=producer.repository, revision=producer.revision,
        workflow_id=producer.workflow_id, workflow_run_id=selection.workflow_run_id, run_attempt=attempt,
        artifact_id=selection.artifact_id, artifact_name=name, archive_digest=digest,
        framework=selection.framework, orchestration_run_id=run_id, producer_reported_outcomes={
            "passed": parsed.passed_candidates, "failed": parsed.failed_candidates,
            "skipped": parsed.skipped_candidates, "blocked": parsed.blocked_candidates})
