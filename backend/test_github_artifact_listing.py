"""Artifact listing remains metadata only and fails closed on mismatches."""
import unittest
from unittest.mock import AsyncMock, patch
import httpx
from backend.orchestration.github_artifact_listing import list_github_run_artifacts
from backend.orchestration.github_run_fetch import VerifiedRunMetadata


class ArtifactListingTests(unittest.IsolatedAsyncioTestCase):
    async def test_matching_artifact_metadata_not_verified(self):
        response = httpx.Response(200, json={
            "total_count": 1,
            "artifacts": [{"id": 42, "name": "test-results", "expired": False,
                           "workflow_run": {"id": 123}}]},
            request=httpx.Request("GET", "https://api.github.com/"))
        with patch("backend.orchestration.github_artifact_listing.fetch_github_run_metadata",
                   new_callable=AsyncMock) as fetch:
            fetch.return_value = VerifiedRunMetadata(
                repository="example/project", workflow_run_id=123,
                head_sha="a" * 40, event="push", status="completed",
                conclusion="success")
            with patch("backend.orchestration.github_artifact_listing.httpx.AsyncClient") as factory:
                factory.return_value.__aenter__.return_value.get = AsyncMock(return_value=response)
                result = await list_github_run_artifacts("example/project", 123, "a" * 40, "token")
        self.assertEqual(result.artifact_ids, [42])
        self.assertFalse(result.artifact_contents_verified)
        self.assertFalse(result.execution_results_verified)

    async def test_foreign_run_artifact_rejected(self):
        response = httpx.Response(200, json={
            "total_count": 1,
            "artifacts": [{"id": 42, "name": "results", "expired": False,
                           "workflow_run": {"id": 999}}]},
            request=httpx.Request("GET", "https://api.github.com/"))
        with patch("backend.orchestration.github_artifact_listing.fetch_github_run_metadata",
                   new_callable=AsyncMock):
            with patch("backend.orchestration.github_artifact_listing.httpx.AsyncClient") as factory:
                factory.return_value.__aenter__.return_value.get = AsyncMock(return_value=response)
                with self.assertRaisesRegex(ValueError, "another workflow"):
                    await list_github_run_artifacts("example/project", 123, "a" * 40, "token")


if __name__ == "__main__":
    unittest.main()
