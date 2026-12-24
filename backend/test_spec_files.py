"""Approved scenarios rendered as test files for the team's own repository."""
import json
import unittest

from backend.orchestration.spec_files import render, steps

SCENARIO = {"scenario_id": "REQ-001-POSITIVE", "requirement_id": "REQ-001",
            "requirement": "Cancelled orders stay cancelled after a refresh", "revision": "a" * 40,
            "preview_file": "demo/orders.html", "test_id": "status", "expected_text": "Cancelled",
            "interactions": [{"action": "click", "test_id": "cancel"}, {"action": "reload"}],
            "additional_assertions": [{"test_id": "cancel-button-state", "expected_text": "Hidden"}]}


class SpecFiles(unittest.TestCase):
    def test_steps_follow_the_approval_exactly(self):
        self.assertEqual(steps(SCENARIO), [
            ("open", "demo/orders.html", None), ("click", "cancel", None), ("reload", None, None),
            ("text", "status", "Cancelled"), ("text", "cancel-button-state", "Hidden")])

    def test_each_framework_gets_a_standard_file(self):
        name, code = render("playwright", SCENARIO)
        self.assertEqual(name, "req-001-positive.spec.ts")
        self.assertIn("import { test, expect } from '@playwright/test';", code)
        self.assertIn('await page.reload();', code)
        name, code = render("cypress", SCENARIO)
        self.assertEqual(name, "req-001-positive.cy.ts")
        self.assertIn('cy.get("[data-testid=\\"cancel\\"]").click();', code)
        self.assertIn("to.equal(\"Cancelled\")", code)
        name, code = render("selenium", SCENARIO)
        self.assertEqual(name, "req-001-positive.selenium.test.mjs")
        self.assertIn("from 'selenium-webdriver'", code)
        self.assertIn("await driver.quit();", code)

    def test_requirement_text_cannot_become_code(self):
        hostile = {**SCENARIO, "expected_text": 'x"); process.exit(1); ("',
                   "requirement": "*/ require('child_process') /*\nnew line"}
        for framework in ("playwright", "cypress", "selenium"):
            _, code = render(framework, hostile)
            self.assertIn(json.dumps('x"); process.exit(1); ("'), code)
            self.assertNotIn("\nnew line", code)
            self.assertNotIn("*/", code)
            for line in code.splitlines():  # requirement text only ever appears inside a one-line comment
                if "child_process" in line:
                    self.assertTrue(line.startswith("// Requirement"), line)

    def test_invalid_approvals_are_refused(self):
        for change in [{"preview_file": "../secret.html"}, {"preview_file": "page.php"},
                       {"test_id": 'a"] , b'}, {"interactions": [{"action": "type", "test_id": "x"}]}]:
            with self.assertRaises(ValueError, msg=str(change)):
                render("playwright", {**SCENARIO, **change})
        with self.assertRaises(ValueError):
            render("puppeteer", SCENARIO)


if __name__ == "__main__":
    unittest.main()
