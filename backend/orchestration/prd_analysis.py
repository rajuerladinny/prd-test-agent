"""Evidence-grounded PRD analysis with source-linked context and ambiguity hints.

Only explicit acceptance-criteria bullets become requirements. Other sections
are context; their text is never silently promoted into test requirements.
"""
import re
from typing import Literal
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


class ContextItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["user_story", "business_rule", "edge_case", "negative_scenario"]
    text: str
    source_section: str
    source_line: int = Field(ge=1)


class AnalysisReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirements: list[Requirement]
    questions: list[str]
    coverage_ready: bool
    total: int = Field(ge=0)
    context: list[ContextItem] = Field(default_factory=list)


AMBIGUOUS = {
    "vague_quality": re.compile(r"\b(fast|quickly|easy|intuitive|user-friendly|seamless|robust)\b", re.I),
    "undefined_reference": re.compile(r"\b(appropriate|relevant|as needed|etc\.)\b", re.I),
}
CONTEXT_HEADINGS = {
    "user stories": "user_story",
    "business rules": "business_rule",
    "edge cases": "edge_case",
    "negative scenarios": "negative_scenario",
}


def extract_context(prd: str) -> list[ContextItem]:
    items: list[ContextItem] = []
    heading = ""
    for line_number, line in enumerate(prd.splitlines(), 1):
        match = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if match:
            heading = match.group(1).strip()
            continue
        kind = CONTEXT_HEADINGS.get(heading.casefold())
        bullet = re.match(r"^\s*[-*]\s+(.+?)\s*$", line)
        if kind and bullet:
            items.append(ContextItem(kind=kind, text=bullet.group(1),
                                     source_section=heading, source_line=line_number))
    return items


def analyze_prd(prd: str) -> AnalysisReport:
    bullets = criteria(prd)
    lines = prd.splitlines()
    section = re.search(r"^## Acceptance criteria[ \t]*\r?$", prd, re.I | re.M)
    if section is None:
        raise ValueError("Use unique bullets under ## Acceptance criteria.")
    # Locate the exact section header and stop at the next heading, matching
    # the behavior of the existing criteria parser.
    start = next(i for i, line in enumerate(lines)
                 if re.match(r"^## Acceptance criteria\s*$", line, re.I))
    source_rows = []
    for i in range(start + 1, len(lines)):
        if re.match(r"^#{1,2}\s+", lines[i]):
            break
        match = re.match(r"^\s*[-*]\s+(.+)$", lines[i])
        if match:
            source_rows.append((i + 1, match.group(1).strip()))
    if [text for _, text in source_rows] != bullets:
        raise ValueError("Acceptance criteria source mapping is inconsistent.")
    found = []
    for number, (line_number, text) in enumerate(source_rows, 1):
        flags = [name for name, pattern in AMBIGUOUS.items() if pattern.search(text)]
        found.append(Requirement(id=f"REQ-{number:03d}", text=text,
                                 source_line=line_number, ambiguity_flags=flags,
                                 testable=not bool(flags)))
    questions = [
        f"{item.id}: Clarify measurable acceptance conditions for '{item.text}'."
        for item in found if item.ambiguity_flags
    ]
    return AnalysisReport(requirements=found, questions=questions,
                          coverage_ready=not questions, total=len(found),
                          context=extract_context(prd))
