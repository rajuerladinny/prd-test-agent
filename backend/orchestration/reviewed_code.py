"""Render reviewed scenarios as safe, skipped framework-specific templates.

Review notes are JSON-encoded as string literals, never inserted as code.
No arbitrary application commands, selectors, or generated code are executed.
"""
import json
import re
from pydantic import BaseModel, ConfigDict
from .scenario_specifications import (
    SpecificationValidationRequest, validate_specifications)
from .test_generation import Framework, GeneratedTest


class ReviewedCodeRequest(SpecificationValidationRequest):
    framework: Framework


class ReviewedCodeReport(BaseModel):
    framework: Framework
    generated: list[GeneratedTest]
    executable_tests: int = 0
    warnings: list[str]


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9_]+", "_", value.lower()).strip("_")
    if not slug or len(slug) > 100:
        raise ValueError("Invalid scenario identifier")
    return slug


def render_reviewed_code(request: ReviewedCodeRequest) -> ReviewedCodeReport:
    report = validate_specifications(SpecificationValidationRequest(
        plan=request.plan, specifications=request.specifications))
    if not report.ready_for_code_generation:
        raise ValueError("Every planned scenario needs explicit reviewer approval")
    specs = {item.scenario_id: item for item in request.specifications}
    generated = []
    for scenario in request.plan.scenarios:
        spec = specs[scenario.scenario_id]
        slug = safe_slug(scenario.scenario_id)
        title = json.dumps(scenario.scenario_id)
        notes = json.dumps({
            "preconditions": spec.preconditions, "input": spec.test_input,
            "expected": spec.expected_result, "route": spec.application_route,
            "selector_notes": spec.selector_notes,
        }, ensure_ascii=True)
        if request.framework == "playwright":
            filename = f"tests/{slug}.spec.ts"
            code = (
                "import { test } from '@playwright/test';\n"
                f"test.skip({title}, async ({{ page }}) => {{\n"
                f"  const reviewedSpec = {notes};\n"
                "  // TODO: implement selectors and assertions; do not enable before review.\n"
                "  void reviewedSpec; void page;\n});\n")
        elif request.framework == "cypress":
            filename = f"cypress/e2e/{slug}.cy.ts"
            code = (
                f"describe({title}, () => {{\n"
                "  it.skip('awaiting implementation review', () => {\n"
                f"    const reviewedSpec = {notes};\n"
                "    // TODO: implement reviewed Cypress commands and assertions.\n"
                "    void reviewedSpec;\n  });\n});\n")
        else:
            filename = f"tests/test_{slug}.py"
            code = (
                "import pytest\n\n"
                "@pytest.mark.skip(reason='Requires reviewed Selenium implementation')\n"
                f"def test_{slug}():\n"
                f"    reviewed_spec = {notes!r}\n"
                "    # TODO: add reviewed driver setup, locators and assertions.\n"
                "    assert reviewed_spec\n")
        generated.append(GeneratedTest(
            requirement_id=scenario.requirement_id, scenario_id=scenario.scenario_id,
            framework=request.framework, filename=filename, content=code,
            executable=False, review_required=True,
            evidence_paths=scenario.evidence_paths))
    return ReviewedCodeReport(
        framework=request.framework, generated=generated,
        warnings=["Review fields are metadata only, not executable steps.",
                  "Every generated test remains skipped until manually implemented and reviewed.",
                  "No tests were executed or written to a repository."])
