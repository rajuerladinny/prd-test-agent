"""Approval-gated GitHub writeback: bundle, GitHub client and service gates."""
import json
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
from fastapi import HTTPException

from backend.orchestration import writeback
from backend.orchestration.github_writeback import (
    WritebackError, allowed_repository, open_draft_pull_request, valid_branch)
from backend.orchestration.writeback_bundle import ROOT, build_bundle, md

RUN_ID = "3f2b1c4d-0000-4000-8000-000000000001"
SHA = "a" * 40


def run(**changes):
    return {"id": RUN_ID, "status": "approved", "framework": "playwright", "repository": "acme/shop",
            "requirements": [], "error": None, **changes}


def review(decision="approved", text="Order can be cancelled"):
    return [{"requirement_id": "REQ-001", "source_line": 4, "requirement": text,
             "review_status": decision, "test_case_ids": []}]


def approval(expected="Cancelled"):
    return [{"scenario": {"scenario_id": "REQ-001-POSITIVE", "revision": SHA, "preview_file": "demo/index.html",
                          "test_id": "status", "expected_text": expected, "interactions": [{"action": "click", "test_id": "cancel"}],
                          "framework": "playwright", "requirement_id": "REQ-001"}}]


def report():
    return [{"scenario_id": "REQ-001-POSITIVE", "revision": SHA, "receipt": {
        "repository": "acme/shop", "revision": SHA, "workflow_id": 7, "workflow_run_id": 99, "run_attempt": 1,
        "artifact_id": 55, "artifact_name": "evidence", "archive_digest": "sha256:" + "b" * 64,
        "framework": "playwright", "producer_reported_outcomes": {"passed": 1},
        "artifact_contents_verified": True, "generated_test_execution_verified": True,
        "verified_coverage_pct": 0}}]


class BundleTests(unittest.TestCase):
    def test_bundle_holds_review_approvals_and_evidence_under_one_folder(self):
        bundle = build_bundle(run(), review(), approval(), report())
        self.assertEqual([f.path for f in bundle.files],
                         [f"{ROOT}/{RUN_ID}/README.md", f"{ROOT}/{RUN_ID}/traceability.json",
                          f"{ROOT}/{RUN_ID}/tests/req-001-positive.spec.ts"])
        spec = bundle.files[2].content
        self.assertIn('await page.goto("demo/index.html");', spec)
        self.assertIn('await page.getByTestId("cancel").click();', spec)
        self.assertIn('await expect(page.getByTestId("status")).toHaveText("Cancelled");', spec)
        self.assertIn("tests/req-001-positive.spec.ts", bundle.files[0].content)
        readme, data = bundle.files[0].content, json.loads(bundle.files[1].content)
        self.assertIn("| REQ-001 | Order can be cancelled | 4 | approved |", readme)
        self.assertIn("never merged automatically", readme)
        self.assertEqual(data["requirements"][0]["decision"], "approved")
        self.assertEqual(data["approved_scenarios"][0]["scenario_id"], "REQ-001-POSITIVE")
        self.assertEqual(data["verified_evidence"][0]["receipt"]["artifact_id"], 55)
        self.assertTrue(bundle.head_branch.startswith("prd-test-agent/3f2b1c4d-"))
        self.assertEqual((bundle.approved_requirements, bundle.approved_scenarios, bundle.verified_reports), (1, 1, 1))

    def test_same_state_same_digest_and_any_change_a_new_one(self):
        first = build_bundle(run(), review(), approval(), report())
        self.assertEqual(first.bundle_digest, build_bundle(run(), review(), approval(), report()).bundle_digest)
        changed = build_bundle(run(), review(), approval(expected="Refunded"), report())
        self.assertNotEqual(first.bundle_digest, changed.bundle_digest)
        self.assertNotEqual(first.head_branch, changed.head_branch)

    def test_untrusted_prd_text_cannot_inject_markdown(self):
        bundle = build_bundle(run(), review(text="Click ![x](https://evil.example/p.png) | <b>now</b>\n# Big"),
                              approval(), [])
        readme = bundle.files[0].content
        self.assertNotIn("![x](", readme)
        self.assertNotIn("<b>", readme)
        self.assertIn("\\!\\[x\\]\\(https://evil.example/p.png\\)", readme)
        self.assertIn("No verified evidence yet", readme)
        self.assertEqual(md("a|b\nc"), "a\\|b c")

    def test_not_ready_states_are_refused(self):
        for args, message in [
            ((run(status="awaiting_approval"), review(), approval(), []), "Approve the run"),
            ((run(repository=None), review(), approval(), []), "no target repository"),
            ((run(), review(decision="pending"), approval(), []), "review decision"),
            ((run(), review(), [], []), "at least one scenario"),
        ]:
            with self.assertRaisesRegex(ValueError, message):
                build_bundle(*args)


class GitHubClientTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bundle = build_bundle(run(), review(), approval(), report())
        self.calls = []

    def transport(self, overrides=None):
        overrides = overrides or {}

        def handle(request: httpx.Request):
            key = (request.method, request.url.path)
            self.calls.append(key)
            if key in overrides:
                return overrides[key](request)
            path = request.url.path
            if request.method == "GET" and path == "/repos/acme/shop":
                return httpx.Response(200, json={"full_name": "acme/shop", "archived": False})
            if request.method == "GET" and path == "/repos/acme/shop/pulls":
                return httpx.Response(200, json=[])
            if request.method == "GET" and path == "/repos/acme/shop/git/ref/heads/main":
                return httpx.Response(200, json={"object": {"sha": "c" * 40}})
            if request.method == "GET" and path.startswith("/repos/acme/shop/git/ref/heads/prd-test-agent/"):
                return httpx.Response(404, json={})
            if request.method == "GET" and path.startswith("/repos/acme/shop/git/commits/"):
                return httpx.Response(200, json={"tree": {"sha": "d" * 40}})
            if request.method == "POST" and path == "/repos/acme/shop/git/trees":
                body = json.loads(request.content)
                assert all(item["path"].startswith(ROOT + "/") for item in body["tree"])
                return httpx.Response(201, json={"sha": "e" * 40})
            if request.method == "POST" and path == "/repos/acme/shop/git/commits":
                return httpx.Response(201, json={"sha": "f" * 40})
            if request.method == "POST" and path == "/repos/acme/shop/git/refs":
                return httpx.Response(201, json={})
            if request.method == "POST" and path == "/repos/acme/shop/pulls":
                body = json.loads(request.content)
                assert body["draft"] is True and body["base"] == "main"
                return httpx.Response(201, json={"number": 12, "html_url": "https://github.com/acme/shop/pull/12",
                                                 "draft": True, "base": {"ref": "main"}})
            return httpx.Response(500, json={})

        return httpx.MockTransport(handle)

    async def test_opens_a_draft_pull_request_and_never_merges(self):
        pr = await open_draft_pull_request(self.bundle, "main", "token", "Acme/Shop", self.transport())
        self.assertEqual((pr.number, pr.draft, pr.reused), (12, True, False))
        self.assertIn(("POST", "/repos/acme/shop/git/refs"), self.calls)
        self.assertFalse(any("merge" in path or method in ("PUT", "PATCH", "DELETE") for method, path in self.calls))

    async def test_repository_outside_the_allowlist_never_reaches_github(self):
        with self.assertRaisesRegex(WritebackError, "allowlist"):
            await open_draft_pull_request(self.bundle, "main", "token", "acme/other", self.transport())
        self.assertEqual(self.calls, [])

    async def test_existing_pull_request_for_the_bundle_is_reused(self):
        existing = lambda request: httpx.Response(200, json=[{  # noqa: E731
            "number": 9, "html_url": "https://github.com/acme/shop/pull/9", "draft": True, "base": {"ref": "main"}}])
        pr = await open_draft_pull_request(self.bundle, "main", "token", "acme/shop",
                                           self.transport({("GET", "/repos/acme/shop/pulls"): existing}))
        self.assertEqual((pr.number, pr.reused), (9, True))
        self.assertNotIn(("POST", "/repos/acme/shop/pulls"), self.calls)

    async def test_branch_with_different_content_is_never_overwritten(self):
        branch_path = "/repos/acme/shop/git/ref/heads/" + self.bundle.head_branch
        overrides = {("GET", branch_path): lambda r: httpx.Response(200, json={"object": {"sha": "9" * 40}})}
        with self.assertRaisesRegex(WritebackError, "different content"):
            await open_draft_pull_request(self.bundle, "main", "token", "acme/shop", self.transport(overrides))
        self.assertNotIn(("POST", "/repos/acme/shop/git/refs"), self.calls)

    async def test_draft_refusal_explains_the_cause(self):
        overrides = {("POST", "/repos/acme/shop/pulls"): lambda r: httpx.Response(422, json={})}
        with self.assertRaisesRegex(WritebackError, "paid GitHub plan"):
            await open_draft_pull_request(self.bundle, "main", "token", "acme/shop", self.transport(overrides))

    async def test_github_errors_do_not_leak_response_bodies(self):
        overrides = {("GET", "/repos/acme/shop"): lambda r: httpx.Response(403, json={"message": "secret detail"})}
        with self.assertRaises(WritebackError) as caught:
            await open_draft_pull_request(self.bundle, "main", "token", "acme/shop", self.transport(overrides))
        self.assertNotIn("secret detail", str(caught.exception))

    def test_branch_and_allowlist_rules(self):
        for good in ("main", "release/2026.11", "feature_x"):
            self.assertTrue(valid_branch(good), good)
        for bad in ("../main", "-x", "a..b", "a//b", "x.lock", "a@{1}", "", "trailing/"):
            self.assertFalse(valid_branch(bad), bad)
        self.assertTrue(allowed_repository("Acme/Shop", " acme/shop , acme/other"))
        self.assertFalse(allowed_repository("acme/shop", ""))


class ServiceGateTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bundle = build_bundle(run(), review(), approval(), report())
        patcher = patch.object(writeback, "current_bundle", return_value=self.bundle)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.run_id = uuid4()

    def test_approval_rejects_a_bundle_that_changed_since_preview(self):
        with self.assertRaises(HTTPException) as caught:
            writeback.approve(self.run_id, "trusted-team",
                              writeback.WritebackApproval(bundle_digest="0" * 64, base_branch="main"))
        self.assertEqual(caught.exception.status_code, 409)

    def test_approval_rejects_an_invalid_base_branch(self):
        with self.assertRaises(HTTPException) as caught:
            writeback.approve(self.run_id, "trusted-team",
                              writeback.WritebackApproval(bundle_digest=self.bundle.bundle_digest, base_branch="../x"))
        self.assertEqual(caught.exception.status_code, 422)

    async def test_opening_needs_server_configuration(self):
        with patch.dict(os.environ, {"WRITEBACK_GITHUB_TOKEN": "", "WRITEBACK_REPOSITORIES": ""}):
            with self.assertRaises(HTTPException) as caught:
                await writeback.open_pull_request(self.run_id, "trusted-team",
                                                  writeback.WritebackOpen(bundle_digest=self.bundle.bundle_digest))
        self.assertEqual(caught.exception.status_code, 503)

    async def test_opening_needs_a_saved_approval_and_respects_in_progress_attempts(self):
        env = {"WRITEBACK_GITHUB_TOKEN": "token", "WRITEBACK_REPOSITORIES": "acme/shop"}
        for row, message in [(None, "Approve this exact bundle"),
                             ({"status": "creating", "base_branch": "main", "busy": True}, "already being opened")]:
            with patch.dict(os.environ, env), patch.object(writeback.storage, "connection") as connect, \
                    patch.object(writeback, "open_draft_pull_request", new_callable=AsyncMock) as opener:
                connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = row
                with self.assertRaises(HTTPException) as caught:
                    await writeback.open_pull_request(self.run_id, "trusted-team",
                                                      writeback.WritebackOpen(bundle_digest=self.bundle.bundle_digest))
                self.assertEqual(caught.exception.status_code, 409)
                self.assertIn(message, caught.exception.detail)
                opener.assert_not_awaited()

    async def test_failed_github_call_is_recorded_and_reported(self):
        env = {"WRITEBACK_GITHUB_TOKEN": "token", "WRITEBACK_REPOSITORIES": "acme/shop"}
        with patch.dict(os.environ, env), patch.object(writeback.storage, "connection") as connect, \
                patch.object(writeback, "open_draft_pull_request",
                             new_callable=AsyncMock, side_effect=WritebackError("GitHub refused")), \
                patch.object(writeback, "_finish") as finish:
            connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = {
                "status": "approved", "base_branch": "main", "busy": False}
            with self.assertRaises(HTTPException) as caught:
                await writeback.open_pull_request(self.run_id, "trusted-team",
                                                  writeback.WritebackOpen(bundle_digest=self.bundle.bundle_digest))
            self.assertEqual(caught.exception.status_code, 502)
            finish.assert_called_once_with(self.run_id, self.bundle.bundle_digest, "failed", error="GitHub refused")

    async def test_connected_repository_uses_a_scoped_app_token_not_the_server_token(self):
        env = {"WRITEBACK_GITHUB_TOKEN": "server-token", "WRITEBACK_REPOSITORIES": "other/repo"}
        opened = writeback.OpenedPullRequest(number=7, url="https://github.com/acme/shop/pull/7",
                                             head_branch=self.bundle.head_branch, base_branch="main", draft=True)
        with patch.dict(os.environ, env), patch.object(writeback.storage, "connection") as connect, \
                patch("backend.orchestration.github_app_service.repository_token",
                      new_callable=AsyncMock, return_value="app-token") as minted, \
                patch.object(writeback, "open_draft_pull_request", new_callable=AsyncMock,
                             return_value=opened) as opener, \
                patch.object(writeback, "_finish"), \
                patch.object(writeback, "list_records", return_value=[writeback.WritebackRecord(
                    bundle_digest=self.bundle.bundle_digest, repository="acme/shop", base_branch="main",
                    head_branch=self.bundle.head_branch, status="opened", approved_at="now")]):
            connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = {
                "status": "approved", "base_branch": "main", "busy": False}
            record = await writeback.open_pull_request(self.run_id, "trusted-team",
                                                       writeback.WritebackOpen(bundle_digest=self.bundle.bundle_digest))
        self.assertEqual(record.status, "opened")
        minted.assert_awaited_once()
        self.assertEqual(minted.await_args.args[1], "acme/shop")
        self.assertEqual(minted.await_args.args[2]["pull_requests"], "write")
        _, base, token, allowlist = opener.await_args.args
        self.assertEqual((token, allowlist), ("app-token", "acme/shop"))

    async def test_unconnected_repository_explains_how_to_connect(self):
        with patch.dict(os.environ, {"WRITEBACK_GITHUB_TOKEN": "", "WRITEBACK_REPOSITORIES": ""}), \
                patch("backend.orchestration.github_app_service.repository_token",
                      new_callable=AsyncMock, return_value=None):
            with self.assertRaises(HTTPException) as caught:
                await writeback.open_pull_request(self.run_id, "trusted-team",
                                                  writeback.WritebackOpen(bundle_digest=self.bundle.bundle_digest))
        self.assertEqual(caught.exception.status_code, 503)
        self.assertIn("Connect GitHub", caught.exception.detail)

    def test_config_reports_setup_without_secrets(self):
        with patch.dict(os.environ, {"WRITEBACK_GITHUB_TOKEN": "secret", "WRITEBACK_REPOSITORIES": "acme/shop"}):
            config = writeback.writeback_config()
        self.assertEqual(config, {"token_configured": True, "allowlist_configured": True,
                                  "github_app_enabled": False})
        self.assertNotIn("secret", json.dumps(config))


if __name__ == "__main__":
    unittest.main()
