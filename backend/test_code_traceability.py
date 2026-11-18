"""Offline PRD-to-code traceability tests."""
import unittest
from backend.orchestration.code_traceability import map_requirements_to_code
from backend.orchestration.github_analysis import RepositorySnapshot, SourceFile
from backend.orchestration.prd_analysis import analyze_prd


class TraceabilityTests(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze_prd("## Acceptance criteria\n- Login validates password\n- Logout clears session")
        self.snapshot = RepositorySnapshot(
            repository="example/project", revision="a" * 40,
            files=[
                SourceFile(path="src/login.ts", revision="a" * 40,
                           content="export function login() {\n  validatePassword(password);\n}"),
                SourceFile(path="src/logout.ts", revision="a" * 40,
                           content="export function logout() {\n  clearSession();\n}"),
            ], missing_paths=["src/missing.ts"])

    def test_evidence_links_to_exact_lines(self):
        report = map_requirements_to_code(self.analysis, self.snapshot)
        self.assertEqual(len(report.mappings), 2)
        self.assertEqual(report.mappings[0].requirement_id, "REQ-001")
        self.assertEqual(report.mappings[0].evidence[0].path, "src/login.ts")
        self.assertEqual(report.mappings[0].evidence[0].line, 1)
        self.assertEqual(report.mappings[0].status, "candidate_only")
        self.assertEqual(report.missing_paths, ["src/missing.ts"])

    def test_no_evidence_is_not_claimed_as_coverage(self):
        self.snapshot.files = []
        report = map_requirements_to_code(self.analysis, self.snapshot)
        self.assertEqual(report.mappings[0].evidence, [])
        self.assertEqual(report.mappings[0].status, "candidate_only")

    def test_revision_mismatch_rejected(self):
        self.snapshot.files[0].revision = "b" * 40
        with self.assertRaises(ValueError):
            map_requirements_to_code(self.analysis, self.snapshot)


if __name__ == "__main__":
    unittest.main()
