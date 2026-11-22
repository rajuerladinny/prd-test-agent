import json
import os
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from . import public_demo
from .app import ROOT, app

BODY = {"prd": "# Feature\n## Acceptance criteria\n- First\n- Second"}


class PublicDemoTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch.dict(os.environ, {"PUBLIC_DEMO": "true"})
    def test_demo_info_and_blocked_private_apis(self):
        self.assertEqual(self.client.get("/api/demo").json(), {"public_demo": True})
        for path in ("/api/workspace/runs", "/api/orchestration/runs"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()["detail"], "Not available in the public demo.")

    @patch.dict(os.environ, {"PUBLIC_DEMO": "false"})
    def test_demo_info_off_by_default(self):
        self.assertEqual(self.client.get("/api/demo").json(), {"public_demo": False})

    @patch.dict(os.environ, {"PUBLIC_DEMO": "true", "OPENAI_API_KEY": "sk-test", "OPENAI_MODEL": "m",
                             "REVIEW_ORIGIN": "https://demo.example.org"})
    @patch("backend.app.draft_steps", new_callable=AsyncMock)
    def test_public_draft_never_calls_provider(self, provider):
        response = self.client.post("/draft", headers={"Origin": "https://demo.example.org"}, json=BODY)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["steps"] for row in response.json()], [[], []])
        provider.assert_not_called()

    @patch.dict(os.environ, {"REVIEW_ORIGIN": "", "RENDER_EXTERNAL_URL": "https://svc.onrender.com"})
    def test_render_origin_is_accepted_for_drafting(self):
        response = self.client.post("/draft", headers={"Origin": "https://svc.onrender.com"}, json=BODY)
        self.assertEqual(response.status_code, 200)

    @patch.dict(os.environ, {"PUBLIC_DEMO": "true", "PRIVATE_DEMO_AUTH": "true"})
    def test_public_and_private_modes_are_exclusive(self):
        with self.assertRaises(RuntimeError):
            public_demo.validate()

    def test_sample_report_is_valid(self):
        report = json.loads((ROOT / "examples/sample-report.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(report["runs"]), 2)
        statuses = {result["status"] for run in report["runs"] for result in run["results"]}
        self.assertTrue({"Passed", "Failed"} <= statuses)
        response = self.client.get("/sample-report.json")
        self.assertEqual(response.status_code, 200)

    @unittest.skipUnless((ROOT / "dist/review/index.html").exists(), "UI not built")
    @patch.dict(os.environ, {"REVIEW_ORIGIN": "https://demo.example.org"})
    def test_link_preview_tags_use_public_url(self):
        page = self.client.get("/").text
        self.assertIn('content="https://demo.example.org/og-image.png"', page)
        self.assertNotIn("__BASE_URL__", page)


if __name__ == "__main__":
    unittest.main()
