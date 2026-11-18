"""Real PostgreSQL integration tests for checkpoint recovery and idempotency.

Set ORCHESTRATION_TEST_DATABASE_URL to a disposable database; the test
creates and drops its own tables and must never run against production.
"""
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi import HTTPException

from backend.orchestration.checkpoints import setup_checkpoints, analyze_with_checkpoint, read_checkpoint
from backend.orchestration.service import start_run, get_run, decide
from backend.orchestration.state import Approval, RunStatus, StartRun

DSN = os.getenv("ORCHESTRATION_TEST_DATABASE_URL")


@unittest.skipUnless(DSN, "Set ORCHESTRATION_TEST_DATABASE_URL for PostgreSQL integration tests")
class PostgresIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DSN:
            return
        cls.env = patch.dict(os.environ, {"ORCHESTRATION_DATABASE_URL": DSN})
        cls.env.start()
        with psycopg.connect(DSN) as conn:
            conn.execute("DROP TABLE IF EXISTS orchestration_runs")
            conn.execute(Path("backend/orchestration/migrations/001_runs.sql").read_text())
        with psycopg.connect(DSN) as conn:
            conn.execute(Path("backend/orchestration/migrations/002_requirement_reviews.sql").read_text())
        setup_checkpoints()

    @classmethod
    def tearDownClass(cls):
        if not DSN:
            return
        with psycopg.connect(DSN) as conn:
            conn.execute("DROP TABLE IF EXISTS orchestration_runs CASCADE")
        cls.env.stop()

    def test_checkpoint_survives_new_connection(self):
        thread = uuid4()
        result = analyze_with_checkpoint(thread, "## Acceptance criteria\n- Login works")
        self.assertEqual(result["status"], "awaiting_approval")
        # read_checkpoint opens a new PostgreSQL connection and graph instance
        recovered = read_checkpoint(thread)
        self.assertEqual(recovered["requirements"], ["Login works"])

    def test_persisted_requirement_review(self):
        from backend.orchestration.review import RequirementDecision
        from backend.orchestration.review_service import save_review, read_review
        run = start_run(StartRun(prd="## Acceptance criteria\\n- Login works"), "team-a")
        result = save_review(run.id, "team-a", [
            RequirementDecision(requirement_id="REQ-001", decision="approved")
        ])
        self.assertTrue(result.ready_for_generation)
        self.assertEqual(read_review(run.id, "team-a").approved_count, 1)
        with self.assertRaises(HTTPException) as unauthorized:
            read_review(run.id, "team-b")
        self.assertEqual(unauthorized.exception.status_code, 404)

    def test_idempotent_create_and_atomic_approval(self):
        payload = StartRun(prd="## Acceptance criteria\n- Logout works")
        first = start_run(payload, "team-a", "same-request")
        again = start_run(payload, "team-a", "same-request")
        self.assertEqual(first.id, again.id)
        self.assertEqual(get_run(first.id, "team-a").id, first.id)
        with self.assertRaises(HTTPException) as unauthorized:
            get_run(first.id, "team-b")
        self.assertEqual(unauthorized.exception.status_code, 404)
        approved = decide(first.id, Approval(approved=True), "team-a")
        self.assertEqual(approved.status, RunStatus.APPROVED)
        with self.assertRaises(HTTPException) as conflict:
            decide(first.id, Approval(approved=True), "team-a")
        self.assertEqual(conflict.exception.status_code, 409)
        with self.assertRaises(HTTPException) as reused:
            start_run(StartRun(prd="## Acceptance criteria\n- Different"), "team-a", "same-request")
        self.assertEqual(reused.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
