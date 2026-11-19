"""M11: framework isolation and tamper resistance before browser execution."""
import unittest
from copy import deepcopy
from uuid import uuid4
from backend.orchestration.verified_artifact import evidence_prefix
from scripts.approved_framework_contract import validate_batch


class FrameworkContractTests(unittest.TestCase):
    def contract(self, framework):
        run = uuid4()
        rows = [{
            "scenario_id": "REQ-001-POSITIVE", "requirement_id": "REQ-001",
            "run_id": str(run), "framework": framework, "repository": "team/repo",
            "revision": "a" * 40, "preview_file": "demo/index.html",
            "test_id": "status", "expected_text": "Pending",
        }]
        return {"scenarios": rows, "artifact_prefix": evidence_prefix(run, framework, rows)}

    def test_supported_frameworks(self):
        for framework in ("playwright", "cypress", "selenium"):
            with self.subTest(framework=framework):
                contract = self.contract(framework)
                self.assertEqual(validate_batch(contract, framework=framework, repository="team/repo", revision="a"*40), contract["scenarios"])

    def test_cross_framework_replay_rejected(self):
        for framework in ("cypress", "selenium"):
            with self.subTest(framework=framework), self.assertRaises(ValueError):
                validate_batch(self.contract("playwright"), framework=framework, repository="team/repo", revision="a"*40)

    def test_tampered_contract_rejected(self):
        for framework in ("cypress", "selenium"):
            contract = self.contract(framework)
            contract["scenarios"][0]["expected_text"] = "Changed"
            with self.subTest(framework=framework), self.assertRaisesRegex(ValueError, "digest mismatch"):
                validate_batch(contract, framework=framework, repository="team/repo", revision="a"*40)

    def test_duplicate_rejected(self):
        contract = self.contract("cypress")
        contract["scenarios"].append(deepcopy(contract["scenarios"][0]))
        with self.assertRaises(ValueError):
            validate_batch(contract, framework="cypress", repository="team/repo", revision="a"*40)


if __name__ == "__main__":
    unittest.main()
