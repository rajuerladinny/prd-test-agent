"""Deterministic, review-gated starter test generation.

Templates are intentionally non-executable TODO scaffolds until a human supplies
application selectors, URLs and assertions. No LLM output is executed.
"""
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .review import ReviewRequest, review_requirements
from .code_traceability import CodeTraceabilityReport


Framework = Literal["playwright", "cypress", "selenium"]


class TestGenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review: ReviewRequest
    framework: Framework
    suite_name: str = Field(default="PRD acceptance", min_length=1, max_length=80)
    code_evidence: CodeTraceabilityReport | None = None


class GeneratedTest(BaseModel):
    requirement_id: str
    scenario_id: str | None = None
    framework: Framework
    filename: str
    content: str
    executable: bool = False
    review_required: bool = True
    evidence_paths: list[str] = Field(default_factory=list)


class TestGenerationReport(BaseModel):
    framework: Framework
    generated: list[GeneratedTest]
    generation_ready: bool
    warnings: list[str]


def safe_label(text: str) -> str:
    """Safe, short comment/title text; prevent multiline and control injection."""
    return re.sub(r"[^a-zA-Z0-9 .,:;!?()/_-]", " ", text).strip()[:120]


def generate_tests(request: TestGenerationRequest) -> TestGenerationReport:
    review = review_requirements(request.review)
    if not review.ready_for_generation:
        raise ValueError("All unambiguous PRD requirements must be explicitly approved before generation")
    evidence_by_id = {}
    if request.code_evidence is not None:
        if request.code_evidence.missing_paths:
            raise ValueError("Code evidence snapshot contains missing paths")
        expected_rows = {row.requirement_id: row for row in review.rows}
        expected_ids = set(expected_rows)
        seen = set()
        for mapping in request.code_evidence.mappings:
            if mapping.requirement_id not in expected_ids or mapping.requirement_id in seen:
                raise ValueError("Code evidence requirement IDs do not match approved PRD")
            row = expected_rows[mapping.requirement_id]
            if mapping.requirement != row.requirement or mapping.source_line != row.source_line:
                raise ValueError("Code evidence requirement text or source line mismatch")
            seen.add(mapping.requirement_id)
            for item in mapping.evidence:
                if item.revision != request.code_evidence.revision:
                    raise ValueError("Code evidence revision mismatch")
            evidence_by_id[mapping.requirement_id] = sorted({item.path for item in mapping.evidence})
        if seen != expected_ids:
            raise ValueError("Code evidence is incomplete for approved PRD")
    generated = []
    for row in review.rows:
        label = safe_label(row.requirement)
        if request.framework == "playwright":
            filename = f"tests/{row.requirement_id.lower()}.spec.ts"
            content = (
                "import { test } from '@playwright/test';\n\n"
                f"test.skip({label!r}, async ({{ page }}) => {{\n"
                "  // TODO: add application navigation, selectors and verifiable assertions.\n"
                "});\n")
        elif request.framework == "cypress":
            filename = f"cypress/e2e/{row.requirement_id.lower()}.cy.ts"
            content = (
                f"describe({label!r}, () => {{\n"
                "  it.skip('requires implementation and assertion review', () => {\n"
                "    // TODO: add application navigation, selectors and verifiable assertions.\n"
                "  });\n});\n")
        else:
            filename = f"tests/test_{row.requirement_id.lower().replace('-', '_')}.py"
            content = (
                "import pytest\n\n"
                "@pytest.mark.skip(reason='Requires reviewed locators and assertions')\n"
                f"def test_{row.requirement_id.lower().replace('-', '_')}():\n"
                f"    \"\"\"{label}\"\"\"\n"
                "    # TODO: configure Selenium driver, navigation, selectors and assertions.\n"
                "    pass\n")
        generated.append(GeneratedTest(
            requirement_id=row.requirement_id, framework=request.framework,
            filename=filename, content=content,
            evidence_paths=evidence_by_id.get(row.requirement_id, [])))
    return TestGenerationReport(
        framework=request.framework, generated=generated, generation_ready=True,
        warnings=["Generated files are skipped templates, not runnable coverage.",
                  "Human review must add real selectors, setup and assertions before enabling tests.",
                  "Code evidence is candidate-only and does not verify assertions or coverage.",
                  "No repository writes or test execution were performed."])
