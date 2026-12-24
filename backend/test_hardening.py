"""Security headers, request IDs, readiness and configuration checks."""
import json
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from . import __version__
from .app import app
from .hardening import config_problems

CLEAN = {name: "" for name in (
    "PRIVATE_DEMO_AUTH", "DEMO_USERNAME", "DEMO_PASSWORD", "REVIEW_ORIGIN", "ENABLE_ORCHESTRATION",
    "ORCHESTRATION_DATABASE_URL", "ORCHESTRATION_API_TOKEN", "ORCHESTRATION_RUNNER_READ_TOKEN",
    "WRITEBACK_GITHUB_TOKEN", "WRITEBACK_REPOSITORIES", "OPENAI_API_KEY", "OPENAI_MODEL")}


class HardeningTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_every_response_gets_security_headers_and_a_request_id(self):
        for response in (self.client.get("/health"), self.client.post("/draft", json={})):
            self.assertEqual(response.headers["x-content-type-options"], "nosniff")
            self.assertEqual(response.headers["x-frame-options"], "DENY")
            self.assertEqual(response.headers["referrer-policy"], "no-referrer")
            self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])
            self.assertRegex(response.headers["x-request-id"], r"^[0-9a-f]{32}$")
        self.assertNotIn("strict-transport-security", self.client.get("/health").headers)

    def test_request_id_from_the_proxy_is_kept_only_when_well_formed(self):
        kept = self.client.get("/health", headers={"X-Request-ID": "render-abc-12345"})
        self.assertEqual(kept.headers["x-request-id"], "render-abc-12345")
        replaced = self.client.get("/health", headers={"X-Request-ID": "bad id <script>"})
        self.assertRegex(replaced.headers["x-request-id"], r"^[0-9a-f]{32}$")

    def test_https_requests_get_hsts(self):
        response = self.client.get("/health", headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(response.headers["strict-transport-security"], "max-age=31536000")

    def test_api_docs_keep_working_without_the_page_policy(self):
        self.assertNotIn("content-security-policy", self.client.get("/docs").headers)

    def test_readiness_reports_features_without_secrets(self):
        settings = {**CLEAN, "OPENAI_API_KEY": "sk-secret-value", "OPENAI_MODEL": "some-model",
                    "WRITEBACK_GITHUB_TOKEN": "ghp_secret"}
        with patch.dict(os.environ, settings):
            response = self.client.get("/ready")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["version"], __version__)
        self.assertTrue(body["features"]["ai_drafting"])
        self.assertFalse(body["features"]["github_writeback"])
        self.assertIsNone(body["database_reachable"])
        self.assertIn("Set both WRITEBACK_GITHUB_TOKEN and WRITEBACK_REPOSITORIES to enable GitHub writeback.",
                      body["configuration_problems"])
        self.assertNotIn("secret", json.dumps(body))

    def test_readiness_fails_when_the_database_is_unreachable(self):
        settings = {**CLEAN, "ENABLE_ORCHESTRATION": "true",
                    "ORCHESTRATION_DATABASE_URL": "postgresql://u:p@127.0.0.1:1/none"}
        with patch.dict(os.environ, settings):
            response = self.client.get("/ready")
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json()["database_reachable"])
        self.assertNotIn("u:p@", response.text)

    def test_http_client_never_logs_request_urls(self):
        import logging
        for name in ("httpx", "httpcore"):
            self.assertGreaterEqual(logging.getLogger(name).getEffectiveLevel(), logging.WARNING)

    def test_config_problems(self):
        with patch.dict(os.environ, CLEAN):
            self.assertEqual(config_problems(), [])
        with patch.dict(os.environ, {**CLEAN, "PRIVATE_DEMO_AUTH": "true", "DEMO_USERNAME": "u",
                                     "DEMO_PASSWORD": "short", "ENABLE_ORCHESTRATION": "true",
                                     "ORCHESTRATION_API_TOKEN": "x" * 40, "ORCHESTRATION_RUNNER_READ_TOKEN": "x" * 40}):
            problems = config_problems()
        self.assertIn("DEMO_PASSWORD is shorter than 16 characters.", problems)
        self.assertIn("ORCHESTRATION_RUNNER_READ_TOKEN must differ from ORCHESTRATION_API_TOKEN.", problems)
        self.assertIn("ENABLE_ORCHESTRATION is on but ORCHESTRATION_DATABASE_URL is missing.", problems)
        self.assertTrue(any(p.startswith("REVIEW_ORIGIN is not set") for p in problems))
        self.assertFalse(any("xxxx" in p or "short" in p.split()[-1] for p in problems))



class WorkspaceAutoSetup(unittest.TestCase):
    def test_runs_only_when_the_workspace_is_configured_and_never_crashes(self):
        from unittest.mock import patch
        from backend import app as app_module
        with patch("backend.setup_workspace.setup") as setup:
            with patch.dict(os.environ, {"ENABLE_ORCHESTRATION": "false", "ORCHESTRATION_DATABASE_URL": "x"}):
                app_module.setup_workspace_on_start()
            setup.assert_not_called()
            with patch.dict(os.environ, {"ENABLE_ORCHESTRATION": "true", "ORCHESTRATION_DATABASE_URL": "x",
                                         "WORKSPACE_AUTO_SETUP": "false"}):
                app_module.setup_workspace_on_start()
            setup.assert_not_called()
            with patch.dict(os.environ, {"ENABLE_ORCHESTRATION": "true", "ORCHESTRATION_DATABASE_URL": "x",
                                         "WORKSPACE_AUTO_SETUP": "true"}):
                app_module.setup_workspace_on_start()
                setup.assert_called_once()
                setup.side_effect = RuntimeError("postgres://user:secret@host/db unreachable")
                with self.assertLogs("prd_test_agent", level="WARNING") as logs:
                    app_module.setup_workspace_on_start()
                self.assertNotIn("secret", "".join(logs.output))

if __name__ == "__main__":
    unittest.main()
