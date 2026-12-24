"""Offline unit tests for read-only GitHub inspection."""
import unittest
from unittest.mock import AsyncMock, patch
import httpx
from backend.orchestration.github_analysis import RepositoryRequest, inspect_public_repository, valid_path


class GitHubAnalysisTests(unittest.IsolatedAsyncioTestCase):
    def test_path_validation(self):
        for path in ("../secret", "/etc/passwd", "a//b", "a/./b", "a\\b", ""):
            self.assertFalse(valid_path(path))
        self.assertTrue(valid_path("src/components/Login.tsx"))

    async def test_pinned_revision_and_missing_file(self):
        sha = "a" * 40
        request = RepositoryRequest(repository="example/project", revision=sha,
                                    paths=["src/App.tsx", "missing.ts"])
        seen = []
        async def fake_get(client, url):
            seen.append(url)
            req = httpx.Request("GET", url)
            if "missing.ts" in url:
                return httpx.Response(404, request=req)
            return httpx.Response(200, content=b"export const App = () => null;",
                                  headers={"content-type": "text/plain"}, request=req)
        with patch.object(httpx.AsyncClient, "get", autospec=True, side_effect=fake_get):
            result = await inspect_public_repository(request)
        self.assertEqual(result.files[0].path, "src/App.tsx")
        self.assertEqual(result.files[0].revision, sha)
        self.assertEqual(result.missing_paths, ["missing.ts"])
        self.assertTrue(all(f"ref={sha}" in url for url in seen))

    async def test_connected_private_repository_is_read_with_its_token(self):
        request = RepositoryRequest(repository="acme/private", revision="c" * 40, paths=["src/App.tsx"])
        seen = []

        async def fake_get(client, url):
            seen.append(client.headers.get("authorization"))
            return httpx.Response(200, content=b"x", headers={"content-type": "text/plain"},
                                  request=httpx.Request("GET", url))
        with patch.object(httpx.AsyncClient, "get", autospec=True, side_effect=fake_get):
            await inspect_public_repository(request, token="installation-token")
            await inspect_public_repository(request)
        self.assertEqual(seen, ["Bearer installation-token", None])

    async def test_rejects_duplicate_paths_before_network(self):
        request = RepositoryRequest(repository="example/project", revision="b" * 40,
                                    paths=["src/a.ts", "src/a.ts"])
        with self.assertRaises(ValueError):
            await inspect_public_repository(request)


if __name__ == "__main__":
    unittest.main()
