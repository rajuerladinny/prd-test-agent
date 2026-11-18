"""Orchestration foundation unit tests; no external services required."""
import os
import unittest
from unittest.mock import patch
from fastapi import HTTPException

from backend.orchestration.graph import graph
from backend.orchestration.router import ensure_enabled
from backend.orchestration.service import start_run, decide, get_run
from backend.orchestration.state import Approval, RunStatus, StartRun


class OrchestrationTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as caught:
                ensure_enabled()
            self.assertEqual(caught.exception.status_code, 404)

    def test_graph_parses_existing_acceptance_criteria(self):
        prd = "## Acceptance criteria\n- User can log in\n- Invalid login shows error"
        run = start_run(StartRun(prd=prd))
        self.assertEqual(run.status, RunStatus.AWAITING_APPROVAL)
        self.assertEqual(len(run.requirements), 2)
        self.assertEqual(get_run(run.id).id, run.id)

    def test_approval_is_single_use(self):
        run = start_run(StartRun(prd="## Acceptance criteria\n- Login works"))
        result = decide(run.id, Approval(approved=True))
        self.assertEqual(result.status, RunStatus.APPROVED)
        with self.assertRaises(HTTPException) as caught:
            decide(run.id, Approval(approved=True))
        self.assertEqual(caught.exception.status_code, 409)

    def test_rejection(self):
        run = start_run(StartRun(prd="## Acceptance criteria\n- Login works"))
        self.assertEqual(decide(run.id, Approval(approved=False)).status, RunStatus.REJECTED)


if __name__ == "__main__":
    unittest.main()
