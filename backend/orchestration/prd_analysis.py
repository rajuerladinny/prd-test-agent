"""Deterministic, evidence-grounded PRD analysis.

No fabricated acceptance criteria: only explicit bullets in the source section
are treated as requirements. Ambiguity signals are review hints, not assertions.
"""
import re
from pydantic import BaseModel, Field, ConfigDict
from backend.drafting import criteria


class Requirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    text: str
    source_section: str = "Acceptance criteria"
    source_line: int = Field(ge=1)
    ambiguity_flags: list[str] = Field(default_factory=list)
    testable: bool = True


class AnalysisReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirements: list[Requirement]
    questions: list[str]
    coverage_ready: bool
    total: int = Field(ge=0)


AMBIGUOUS = {
    "vague_quality": re.compile(r"\b(fast|quickly|easy|intuitive|user-friendly|seamless|robust)\b", re.I),
    "undefined_reference": re.compile(r"\b(appropriate|relevant|as needed|etc\.)\b", re.I),
}


def analyze_prd(prd: str) -> AnalysisReport:
    bullets = criteria(prd)  # Reuse existing unique acceptance-criteria validation.
    lines = prd.splitlines()
    section_start = next(i for i, line in enumerate(lines)
                         if re.match(r"^## Acceptance criteria\s*$", line, re.I))
    found: list[Requirement] = []
    index = section_start + 1
    for number, text in enumerate(bullets, 1):
        while index < len(lines):
            candidate = re.match(r"^\s*[-*]\s+(.+)$", lines[index])
            if candidate and candidate.group(1).strip() == text:
                break
            index += 1
        if index >= len(lines):
            raise ValueError("Could not locate acceptance criterion in source.")
        flags = [name for name, pattern in AMBIGUOUS.items() if pattern.search(text)]
        found.append(Requirement(id=f"REQ-{number:03d}", text=text,
                                 source_line=index + 1, ambiguity_flags=flags,
                                 testable=not bool(flags)))
        index += 1
    questions = [
        f"{item.id}: Clarify measurable acceptance conditions for '{item.text}'."
        for item in found if item.ambiguity_flags
    ]
    return AnalysisReport(requirements=found, questions=questions,
                          coverage_ready=not questions, total=len(found))
