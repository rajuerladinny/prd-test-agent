"""Unit tests for orchestration transitions without requiring a live PostgreSQL instance."""
import os
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi import HTTPException

from backend.orchestration.router import require_owner
from backend.orchestration.service import start_run, decide, get_run
from backend.orchestration.state import Approval, RunStatus, RunView, StartRun


class OrchestrationTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as caught:
                require_owner("Bearer any")
            self.assertEqual(caught.exception.status_code, 404)

    def test_authentication(self):
        with patch.dict(os.environ, {"ENABLE_ORCHESTRATION": "true", "ORCHESTRATION_API_TOKEN": "secret"}):
            self.assertEqual(require_owner("Bearer secret"), "trusted-team")
            with self.assertRaises(HTTPException) as caught:
                require_owner("Bearer wrong")
            self.assertEqual(caught.exception.status_code, 401)

    def test_graph_parses_and_persists(self):
        prd = "## Acceptance criteria\n- User can log in\n- Invalid login shows error"
        with patch("backend.orchestration.storage.insert_run", side_effect=lambda run, owner: run) as insert:
            run = start_run(StartRun(prd=prd), "trusted-team")
        self.assertEqual(run.status, RunStatus.AWAITING_APPROVAL)
        self.assertEqual(len(run.requirements), 2)
        insert.assert_called_once()

    def test_approval_delegates_to_atomic_storage(self):
        run_id = uuid4()
        expected = RunView(id=run_id, status=RunStatus.APPROVED, framework="playwright")
        with patch("backend.orchestration.storage.update_approval", return_value=expected) as update:
            result = decide(run_id, Approval(approved=True), "trusted-team")
        self.assertEqual(result.status, RunStatus.APPROVED)
        update.assert_called_once_with(run_id, "trusted-team", True)

    def test_read_is_owner_scoped(self):
        run_id = uuid4()
        expected = RunView(id=run_id, status=RunStatus.FAILED, framework="selenium")
        with patch("backend.orchestration.storage.read_run", return_value=expected) as read:
            self.assertEqual(get_run(run_id, "trusted-team"), expected)
        read.assert_called_once_with(run_id, "trusted-team")


if __name__ == "__main__":
    unittest.main()
