import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from .app import app
from .drafting import ProviderError, criteria

ORIGIN = {"Origin": "http://127.0.0.1:4173"}
BODY = {"prd": "# Feature\n## Acceptance criteria\n- First\n- Second\n## Notes\n- Ignore"}


class DraftApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch.dict("os.environ", {"OPENAI_API_KEY": ""})
    def test_review_contract(self):
        response = self.client.post("/draft", headers=ORIGIN, json=BODY)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [{"text": text, "approved": False, "steps": []} for text in ["First", "Second"]])

    def test_input_boundaries(self):
        self.assertEqual(self.client.post("/draft", json=BODY).status_code, 403)
        self.assertEqual(self.client.post("/draft", headers=ORIGIN, content=b"x" * 100001).status_code, 413)
        self.assertEqual(self.client.post("/draft", headers=ORIGIN, json={"prd": "missing"}).status_code, 422)

    @patch("backend.app.draft_steps", new_callable=AsyncMock, side_effect=ProviderError("Provider unavailable"))
    def test_provider_failure(self, _mock):
        self.assertEqual(self.client.post("/draft", headers=ORIGIN, json=BODY).status_code, 502)

    def test_health_and_sample(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/plan.json").status_code, 200)
        prd = self.client.get("/home-insurance.md").text
        plan = self.client.get("/home-insurance-plan.json").json()["requirements"]
        self.assertEqual([row["text"] for row in plan], criteria(prd))
