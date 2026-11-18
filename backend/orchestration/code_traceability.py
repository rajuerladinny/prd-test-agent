"""Deterministic, evidence-linked PRD-to-source candidate mapping.

This is a retrieval heuristic, not proof that a requirement is implemented.
It never claims test coverage or generates fabricated test IDs.
"""
import re
from pydantic import BaseModel, Field
from .github_analysis import RepositorySnapshot
from .prd_analysis import AnalysisReport


_STOPWORDS = frozenset("a an and are as at be by can for from in into is it of on or should that the their then this to user users when with works".split())


def tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z][a-z0-9_]{2,}", text.casefold())
            if token not in _STOPWORDS}


class CodeEvidence(BaseModel):
    path: str
    revision: str
    line: int = Field(ge=1)
    excerpt: str
    matched_terms: list[str]
    score: float = Field(ge=0, le=1)


class RequirementCodeMapping(BaseModel):
    requirement_id: str
    requirement: str
    source_line: int
    status: str = "candidate_only"
    evidence: list[CodeEvidence] = Field(default_factory=list)


class CodeTraceabilityReport(BaseModel):
    repository: str
    revision: str
    mappings: list[RequirementCodeMapping]
    missing_paths: list[str]


def map_requirements_to_code(analysis: AnalysisReport, snapshot: RepositorySnapshot,
                             max_evidence_per_requirement: int = 5) -> CodeTraceabilityReport:
    if not 1 <= max_evidence_per_requirement <= 20:
        raise ValueError("Evidence limit must be between 1 and 20")
    mappings = []
    for requirement in analysis.requirements:
        query = tokens(requirement.text)
        matches = []
        for file in snapshot.files:
            if file.revision != snapshot.revision:
                raise ValueError("File revision does not match repository snapshot")
            for line_number, line in enumerate(file.content.splitlines(), 1):
                found = query.intersection(tokens(line))
                if not found or not query:
                    continue
                matches.append(CodeEvidence(
                    path=file.path, revision=file.revision, line=line_number,
                    excerpt=line[:240], matched_terms=sorted(found),
                    score=round(len(found) / len(query), 4)))
        matches.sort(key=lambda item: (-item.score, item.path, item.line))
        mappings.append(RequirementCodeMapping(
            requirement_id=requirement.id, requirement=requirement.text,
            source_line=requirement.source_line,
            evidence=matches[:max_evidence_per_requirement]))
    return CodeTraceabilityReport(repository=snapshot.repository, revision=snapshot.revision,
                                  mappings=mappings, missing_paths=snapshot.missing_paths)
