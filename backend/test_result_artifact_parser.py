import json
import unittest
from backend.orchestration.result_artifact_parser import parse_untrusted_results


class ArtifactParserTests(unittest.TestCase):
    def test_parses_candidates_without_verification(self):
        raw = json.dumps({"results": [{"scenario_id": "S1", "requirement_id": "R1",
                                        "status": "passed"}]}).encode()
        report = parse_untrusted_results(raw, {"S1": "R1"})
        self.assertEqual(report.passed_candidates, 1)
        self.assertFalse(report.verified_results)
        self.assertEqual(report.verified_coverage_pct, 0)

    def test_duplicate_scenario_rejected(self):
        row = {"scenario_id": "S1", "requirement_id": "R1", "status": "failed"}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            parse_untrusted_results(json.dumps({"results": [row, row]}).encode(), {"S1": "R1"})

    def test_unknown_scenario_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown"):
            parse_untrusted_results(json.dumps({"results": [
                {"scenario_id": "S2", "requirement_id": "R1", "status": "passed"}]}).encode(), {"S1": "R1"})

    def test_oversized_artifact_rejected(self):
        with self.assertRaisesRegex(ValueError, "exceeds"):
            parse_untrusted_results(b"x" * (1024 * 1024 + 1), {})

    def test_unexpected_fields_rejected(self):
        with self.assertRaisesRegex(ValueError, "Malformed"):
            parse_untrusted_results(json.dumps({"results": [
                {"scenario_id": "S1", "requirement_id": "R1", "status": "passed",
                 "claimed_verified": True}]}).encode(), {"S1": "R1"})


if __name__ == "__main__":
    unittest.main()
