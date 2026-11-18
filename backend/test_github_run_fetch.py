"""GitHub run metadata is fetched server-side and cannot be caller forged."""
import unittest
from unittest.mock import AsyncMock, patch
import httpx
from backend.orchestration.github_run_fetch import fetch_github_run_metadata


class GitHubFetchTests(unittest.IsolatedAsyncioTestCase):
    async def test_successful_metadata_still_does_not_verify_artifacts(self):
        data = {"id": 123, "head_sha": "a" * 40, "status": "completed",
                "conclusion": "success", "event": "push",
                "repository": {"full_name": "example/project"}}
        response = httpx.Response(200, json=data, request=httpx.Request("GET", "https://api.github.com/"))
        with patch("backend.orchestration.github_run_fetch.httpx.AsyncClient") as factory:
            client = factory.return_value.__aenter__.return_value
            client.get = AsyncMock(return_value=response)
            report = await fetch_github_run_metadata("example/project", 123, "a" * 40, "token")
        self.assertTrue(report.metadata_fetched_from_github)
        self.assertFalse(report.artifacts_verified)
        self.assertFalse(report.execution_results_verified)
        self.assertEqual(report.head_sha, "a" * 40)

    async def test_forged_revision_rejected(self):
        data = {"id": 123, "head_sha": "b" * 40, "status": "completed",
                "conclusion": "success", "repository": {"full_name": "example/project"}}
        response = httpx.Response(200, json=data, request=httpx.Request("GET", "https://api.github.com/"))
        with patch("backend.orchestration.github_run_fetch.httpx.AsyncClient") as factory:
            factory.return_value.__aenter__.return_value.get = AsyncMock(return_value=response)
            with self.assertRaisesRegex(ValueError, "revision"):
                await fetch_github_run_metadata("example/project", 123, "a" * 40, "token")

    async def test_invalid_repo_rejected_before_network(self):
        with self.assertRaisesRegex(ValueError, "repository"):
            await fetch_github_run_metadata("../other", 123, "a" * 40, "token")


if __name__ == "__main__":
    unittest.main()
