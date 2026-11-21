"""Private demo authentication checks without network calls."""
import base64
import os
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.private_demo_auth import PrivateDemoAuth


def client():
    app = FastAPI()
    app.add_middleware(PrivateDemoAuth)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/private")
    def private():
        return {"private": True}

    return TestClient(app)


class PrivateDemoTests(unittest.TestCase):
    def test_missing_credentials_fail_closed(self):
        with patch.dict(os.environ, {"DEMO_USERNAME": "", "DEMO_PASSWORD": ""}):
            with client() as c:
                self.assertEqual(c.get("/private").status_code, 503)

    def test_reject_anonymous_and_wrong_credentials(self):
        with patch.dict(os.environ, {"DEMO_USERNAME": "owner", "DEMO_PASSWORD": "strong-example"}):
            with client() as c:
                self.assertEqual(c.get("/private").status_code, 401)
                self.assertEqual(c.get("/private", auth=("owner", "wrong")).status_code, 401)
                self.assertEqual(c.get("/private", headers={"Authorization": "Basic !!!"}).status_code, 401)
                self.assertEqual(c.get("/private", auth=("owner", "strong-example")).status_code, 200)

    def test_non_ascii_input_is_rejected_without_server_error(self):
        value = base64.b64encode("oŵner:wrong".encode("utf-8")).decode("ascii")
        with patch.dict(os.environ, {"DEMO_USERNAME": "owner", "DEMO_PASSWORD": "strong-example"}):
            with client() as c:
                self.assertEqual(c.get("/private", headers={"Authorization": "Basic " + value}).status_code, 401)

    def test_health_is_minimal_and_public(self):
        with patch.dict(os.environ, {"DEMO_USERNAME": "owner", "DEMO_PASSWORD": "strong-example"}):
            with client() as c:
                self.assertEqual(c.get("/health").json(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
