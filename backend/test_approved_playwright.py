"""Regression checks for the M9 immutable approval input boundary."""
import unittest
from unittest.mock import patch, MagicMock
from uuid import uuid4
from fastapi import HTTPException
from pydantic import ValidationError

from backend.orchestration.approved_playwright import ApprovalInput, read_case_for_runner, read_batch_for_runner


class ApprovalInputTests(unittest.TestCase):
    def valid(self, **overrides):
        data = dict(revision="a" * 40, preview_file="demo/index.html",
                    test_id="order-status", expected_text="Approved")
        data.update(overrides)
        return ApprovalInput.model_validate(data)

    def test_runner_reads_human_approved_contract_without_owner_impersonation(self):
        run_id = uuid4()
        snapshot = {"scenario_id": "S1", "requirement_id": "R1", "framework": "playwright"}
        conn = MagicMock()
        conn.execute.return_value.fetchone.return_value = {"snapshot": snapshot}
        manager = MagicMock()
        manager.__enter__.return_value = conn
        with patch("backend.orchestration.approved_playwright.storage.connection", return_value=manager):
            contract = read_case_for_runner(run_id, "S1", "a" * 40)
        self.assertEqual(contract["scenario"], snapshot)
        sql = conn.execute.call_args.args[0]
        self.assertIn("a.approved_by=r.owner_id", sql)
        self.assertNotIn("a.approved_by=%s", sql)
        self.assertEqual(len(conn.execute.call_args.args[1]), 3)

    def test_runner_rejects_missing_approval(self):
        conn = MagicMock()
        conn.execute.return_value.fetchone.return_value = None
        manager = MagicMock()
        manager.__enter__.return_value = conn
        with patch("backend.orchestration.approved_playwright.storage.connection", return_value=manager):
            with self.assertRaises(HTTPException) as error:
                read_case_for_runner(uuid4(), "S1", "a" * 40)
        self.assertEqual(error.exception.status_code, 404)

    def test_multiple_approved_assertions(self):
        value = self.valid(additional_assertions=[
            {"test_id": "status", "expected_text": "Pending"},
            {"test_id": "order-id", "expected_text": "Order 123"},
        ])
        self.assertEqual(len(value.additional_assertions), 2)

    def test_reject_too_many_assertions(self):
        with self.assertRaises(ValidationError):
            self.valid(additional_assertions=[
                {"test_id": "status", "expected_text": "Pending"} for _ in range(10)
            ])

    def test_reject_malformed_additional_assertions(self):
        for assertion in (
            {"test_id": "../bad", "expected_text": "Pending"},
            {"test_id": "status", "expected_text": " Pending"},
            {"test_id": "status", "expected_text": "Pending", "approved": True},
        ):
            with self.subTest(assertion=assertion), self.assertRaises(ValidationError):
                self.valid(additional_assertions=[assertion])

    def test_batch_contract_requires_all_approvals(self):
        run_id = uuid4()
        ids = ["REQ-001-POSITIVE", "REQ-002-NEGATIVE"]
        snapshot = {"scenario_id": ids[0], "run_id": str(run_id),
                    "revision": "a" * 40, "framework": "playwright",
                    "repository": "team/repo"}
        conn = MagicMock()
        conn.execute.return_value.fetchall.return_value = [
            {"scenario_id": ids[0], "snapshot": snapshot}]
        manager = MagicMock()
        manager.__enter__.return_value = conn
        with patch("backend.orchestration.approved_playwright.storage.connection", return_value=manager):
            with self.assertRaises(HTTPException) as error:
                read_batch_for_runner(run_id, ids, "a" * 40)
        self.assertEqual(error.exception.status_code, 404)

    def test_batch_contract_preserves_requested_order(self):
        run_id = uuid4()
        ids = ["REQ-001-POSITIVE", "REQ-002-NEGATIVE"]
        snapshots = [
            {"scenario_id": item, "run_id": str(run_id), "revision": "a" * 40,
             "framework": "playwright", "repository": "team/repo",
             "requirement_id": "REQ-001"} for item in ids]
        conn = MagicMock()
        conn.execute.return_value.fetchall.return_value = [
            {"scenario_id": ids[1], "snapshot": snapshots[1]},
            {"scenario_id": ids[0], "snapshot": snapshots[0]}]
        manager = MagicMock()
        manager.__enter__.return_value = conn
        with patch("backend.orchestration.approved_playwright.storage.connection", return_value=manager):
            result = read_batch_for_runner(run_id, ids, "a" * 40)
        self.assertEqual(result["scenarios"], snapshots)
        self.assertTrue(result["artifact_prefix"].startswith("prd-results-"))

    def test_batch_rejects_duplicates_and_invalid_ids(self):
        for ids in ([], ["REQ-001-POSITIVE"] * 2, ["../escape"],
                    ["REQ-001-POSITIVE"] * 11):
            with self.subTest(ids=ids), self.assertRaises(HTTPException):
                read_batch_for_runner(uuid4(), ids, "a" * 40)

    def test_valid_nested_html(self):
        self.assertEqual(self.valid().preview_file, "demo/index.html")

    def test_reject_traversal(self):
        for path in ("../index.html", "demo/../index.html", "/index.html",
                     "demo//index.html", "demo/./index.html", "demo/index.js"):
            with self.subTest(path=path), self.assertRaises(ValidationError):
                self.valid(preview_file=path)

    def test_reject_untrusted_revision(self):
        for revision in ("a" * 39, "A" * 40, "../" + "a" * 37):
            with self.subTest(revision=revision), self.assertRaises(ValidationError):
                self.valid(revision=revision)

    def test_reject_invalid_assertion(self):
        for text in ("", " ", " Approved", "Approved "):
            with self.subTest(text=text), self.assertRaises(ValidationError):
                self.valid(expected_text=text)

    def test_reject_extra_fields(self):
        with self.assertRaises(ValidationError):
            self.valid(approved_by="forged-user")

    def test_reject_wrong_field_types(self):
        with self.assertRaises(ValidationError):
            self.valid(test_id=123)


if __name__ == "__main__":
    unittest.main()
