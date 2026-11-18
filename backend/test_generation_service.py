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


if __name__ == "__main__":
    unittest.main()
