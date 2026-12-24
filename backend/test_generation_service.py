"""Generation tests: owner-scoped row lock and persisted decisions."""
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4
from fastapi import HTTPException
from backend.orchestration.generation_service import generate_for_run
from backend.orchestration.prd_analysis import analyze_prd


class GenerationServiceTests(unittest.TestCase):
    def setUp(self):
        self.run_id = uuid4()
        self.analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        self.checkpoint = {"analysis": self.analysis.model_dump()}

    def mock_db(self, status="awaiting_approval", decisions=None):
        if decisions is None:
            decisions = [{"requirement_id": "REQ-001", "decision": "approved", "reason": None}]
        cursor = MagicMock()
        cursor.fetchone.return_value = {"status": status}
        cursor.fetchall.return_value = decisions
        db = MagicMock()
        db.__enter__.return_value.cursor.return_value.__enter__.return_value = cursor
        return db, cursor

    @patch("backend.orchestration.generation_service.storage.connection")
    @patch("backend.orchestration.generation_service.get_checkpoint")
    def test_persisted_review_is_required(self, checkpoint, connection):
        checkpoint.return_value = self.checkpoint
        db, cursor = self.mock_db()
        connection.return_value = db
        result = generate_for_run(self.run_id, "owner-a", "playwright")
        self.assertEqual(len(result.generated), 1)
        checkpoint.assert_called_once_with(self.run_id, "owner-a")
        self.assertIn("FOR UPDATE", cursor.execute.call_args_list[0].args[0])
        self.assertEqual(cursor.execute.call_args_list[0].args[1], (self.run_id, "owner-a"))

    @patch("backend.orchestration.generation_service.storage.connection")
    @patch("backend.orchestration.generation_service.get_checkpoint")
    def test_pending_review_is_blocked(self, checkpoint, connection):
        checkpoint.return_value = self.checkpoint
        connection.return_value, _ = self.mock_db(decisions=[])
        with self.assertRaises(HTTPException) as raised:
            generate_for_run(self.run_id, "owner-a", "selenium")
        self.assertEqual(raised.exception.status_code, 409)

    @patch("backend.orchestration.generation_service.storage.connection")
    @patch("backend.orchestration.generation_service.get_checkpoint")
    def test_ineligible_run_is_blocked(self, checkpoint, connection):
        checkpoint.return_value = self.checkpoint
        connection.return_value, _ = self.mock_db(status="rejected")
        with self.assertRaises(HTTPException) as raised:
            generate_for_run(self.run_id, "owner-a", "cypress")
        self.assertEqual(raised.exception.status_code, 409)

    @patch("backend.orchestration.generation_service.storage.connection")
    @patch("backend.orchestration.generation_service.get_checkpoint")
    def test_missing_run_is_blocked(self, checkpoint, connection):
        checkpoint.return_value = self.checkpoint
        db, cursor = self.mock_db()
        cursor.fetchone.return_value = None
        connection.return_value = db
        with self.assertRaises(HTTPException) as raised:
            generate_for_run(self.run_id, "owner-a", "playwright")
        self.assertEqual(raised.exception.status_code, 404)

    @patch("backend.orchestration.generation_service.get_run")
    @patch("backend.orchestration.generation_service.generate_for_run")
    @patch("backend.orchestration.generation_service.inspect_public_repository")
    @patch("backend.orchestration.generation_service.get_checkpoint")
    def test_server_fetches_pinned_source(self, checkpoint, inspect, generate, get_run):
        import asyncio
        from backend.orchestration.generation_service import generate_with_verified_repository
        from backend.orchestration.github_analysis import RepositoryRequest, RepositorySnapshot, SourceFile
        checkpoint.return_value = self.checkpoint
        get_run.return_value = type("Run", (), {"repository": "example/project"})()
        request = RepositoryRequest(repository="example/project", revision="a" * 40,
                                    paths=["src/login.ts"])
        inspect.return_value = RepositorySnapshot(
            repository="example/project", revision="a" * 40,
            files=[SourceFile(path="src/login.ts", revision="a" * 40,
                              content="function login() { password; }")], missing_paths=[])
        asyncio.run(generate_with_verified_repository(self.run_id, "owner-a", "playwright", request))
        inspect.assert_awaited_once_with(request, None)  # public read: no GitHub App token
        evidence = generate.call_args.args[3]
        self.assertEqual(evidence.revision, "a" * 40)
        self.assertEqual(evidence.mappings[0].requirement_id, "REQ-001")


if __name__ == "__main__":
    unittest.main()
