import json
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from .github_app_setup import homepage_origin, router, setup_plan

ENV = {
    "ENABLE_ORCHESTRATION": "true",
    "ORCHESTRATION_API_TOKEN": "test-owner-only",
    "ENABLE_GITHUB_APP_SETUP": "true",
    "GITHUB_APP_HOMEPAGE": "https://agent.example.com",
}
AUTH = {"Authorization": "Bearer test-owner-only"}


class GitHubAppSetupTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)

    def test_read_profile_requests_no_write_access(self):
        plan = setup_plan("https://Agent.Example.com/")
        self.assertEqual(plan["manifest"]["url"], "https://agent.example.com")
        self.assertEqual(plan["manifest"]["default_permissions"],
                         {"metadata": "read", "contents": "read", "actions": "read"})
        self.assertFalse(plan["registration_flow_implemented"])
        self.assertFalse(plan["installation_authentication_implemented"])
        self.assertFalse(plan["manifest"]["public"])
        self.assertFalse(plan["manifest"]["request_oauth_on_install"])
        self.assertEqual(plan["manifest"]["default_events"], [])
        for key in ("callback_urls", "redirect_url", "setup_url", "hook_attributes"):
            self.assertNotIn(key, plan["manifest"])

    def test_writeback_is_an_explicit_separate_profile(self):
        read = setup_plan("https://agent.example.com")
        write = setup_plan("https://agent.example.com", "writeback")
        self.assertEqual(write["manifest"]["default_permissions"],
                         {"metadata": "read", "contents": "write", "actions": "read", "pull_requests": "write"})
        self.assertEqual(read["manifest"]["default_permissions"]["contents"], "read")
        with self.assertRaises(ValueError):
            setup_plan("https://agent.example.com", "admin")

    def test_rejects_unsafe_or_ambiguous_homepage_without_echoing_it(self):
        for value in ("", "http://agent.example.com", "https://user:secret@agent.example.com",
                      "https://agent.example.com/path", "https://agent.example.com?token=secret",
                      "https://agent.example.com#fragment", "https://127.0.0.1",
                      "https://[::1]", "https://localhost", "https://foo.localhost",
                      "https://agent.example.com:8443", " https://agent.example.com",
                      "https://agent.example.com\n", "https://-bad.example.com",
                      "https://agent.example.com\\evil"):
            with self.subTest(value=value), self.assertRaises(ValueError) as caught:
                homepage_origin(value)
            self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(homepage_origin("https://agent.example.com:443"), "https://agent.example.com")

    @patch.dict("os.environ", ENV, clear=True)
    def test_route_requires_owner_and_feature_flag(self):
        self.assertEqual(self.client.get("/api/orchestration/github-app/setup").status_code, 401)
        self.assertEqual(self.client.get("/api/orchestration/github-app/setup",
                         headers={"Authorization": "Bearer wrong"}).status_code, 401)
        response = self.client.get("/api/orchestration/github-app/setup", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["profile"], "read")
        self.assertEqual(self.client.get("/api/orchestration/github-app/setup?profile=admin",
                         headers=AUTH).status_code, 422)
        with patch.dict("os.environ", {"ENABLE_GITHUB_APP_SETUP": "false"}):
            self.assertEqual(self.client.get("/api/orchestration/github-app/setup", headers=AUTH).status_code, 404)
        with patch.dict("os.environ", {"ENABLE_ORCHESTRATION": "false"}):
            self.assertEqual(self.client.get("/api/orchestration/github-app/setup", headers=AUTH).status_code, 404)

    @patch.dict("os.environ", {**ENV, "GITHUB_APP_HOMEPAGE": "https://user:secret@agent.example.com"}, clear=True)
    def test_configuration_error_is_generic(self):
        response = self.client.get("/api/orchestration/github-app/setup", headers=AUTH)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", response.text)

    @patch.dict("os.environ", {**ENV, "GITHUB_APP_PRIVATE_KEY": "private-key-sentinel",
                              "GITHUB_APP_CLIENT_SECRET": "client-secret-sentinel"}, clear=True)
    def test_response_never_contains_secrets(self):
        response = self.client.get("/api/orchestration/github-app/setup?profile=writeback", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        serialized = json.dumps(response.json())
        for value in ("private-key-sentinel", "client-secret-sentinel", "test-owner-only"):
            self.assertNotIn(value, serialized)
