"""Unit tests for orchestration without a live PostgreSQL instance."""
import os
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app import app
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
        with patch("backend.orchestration.service.analyze_with_checkpoint", return_value={"status": "awaiting_approval", "requirements": ["User can log in", "Invalid login shows error"]}), patch("backend.orchestration.storage.insert_run", side_effect=lambda run, owner, key, digest: run) as insert:
            run = start_run(StartRun(prd=prd), "trusted-team", "req-123")
        self.assertEqual(run.status, RunStatus.AWAITING_APPROVAL)
        self.assertEqual(len(run.requirements), 2)
        self.assertEqual(insert.call_args.args[2], "req-123")
        self.assertEqual(len(insert.call_args.args[3]), 64)

    def test_checkpoint_read_checks_owner(self):
        run_id = uuid4()
        with patch("backend.orchestration.storage.read_run") as owner_check, patch("backend.orchestration.service.read_checkpoint", return_value={"status": "awaiting_approval", "requirements": ["Login"]}):
            from backend.orchestration.service import get_checkpoint
            state = get_checkpoint(run_id, "trusted-team")
        owner_check.assert_called_once_with(run_id, "trusted-team")
        self.assertEqual(state["requirements"], ["Login"])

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

    def test_http_flag_and_auth(self):
        client = TestClient(app)
        payload = {"prd": "## Acceptance criteria\n- Login works"}
        with patch.dict(os.environ, {"ENABLE_ORCHESTRATION": "false"}):
            self.assertEqual(client.post("/api/orchestration/runs", json=payload).status_code, 404)
        with patch.dict(os.environ, {"ENABLE_ORCHESTRATION": "true", "ORCHESTRATION_API_TOKEN": "secret"}):
            self.assertEqual(client.post("/api/orchestration/runs", json=payload).status_code, 401)
            with patch("backend.orchestration.router.start_run") as start:
                start.return_value = RunView(id=uuid4(), status=RunStatus.AWAITING_APPROVAL, framework="playwright")
                response = client.post("/api/orchestration/runs", json=payload,
                    headers={"Authorization": "Bearer secret", "Idempotency-Key": "test-1"})
                self.assertEqual(response.status_code, 201)
                self.assertEqual(start.call_args.args[2], "test-1")


if __name__ == "__main__":
    unittest.main()
