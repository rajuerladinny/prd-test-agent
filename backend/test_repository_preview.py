"""Public repository preview: read-only GitHub metadata for the test-file download."""
import json
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from fastapi import HTTPException

from backend import repository_preview as rp


def github(routes):
    def handler(request):
        for (path, status, body) in routes:
            if request.url.path == path:
                if isinstance(body, str):
                    return httpx.Response(status, text=body)
                return httpx.Response(status, json=body)
        return httpx.Response(404, json={})
    return httpx.MockTransport(handler)


class Helpers(unittest.TestCase):
    def test_folders_follow_the_repository_layout(self):
        self.assertEqual(rp.suggest_folders({"e2e", "src"}, False)["playwright"], "e2e/prd-test-agent")
        self.assertEqual(rp.suggest_folders({"cypress"}, True)["cypress"], "cypress/e2e/prd-test-agent")
        self.assertEqual(rp.suggest_folders(set(), False),
                         {"playwright": "tests/prd-test-agent", "cypress": "cypress/e2e/prd-test-agent",
                          "selenium": "tests/prd-test-agent"})

    def test_frameworks_from_package_json(self):
        pkg = json.dumps({"devDependencies": {"@playwright/test": "1", "cypress": "13"}})
        self.assertEqual(rp.detect_frameworks(pkg), ["playwright", "cypress"])
        self.assertEqual(rp.detect_frameworks("not json"), [])
        self.assertEqual(rp.detect_frameworks(None), [])


class Reading(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        rp._cache.clear()

    async def test_reads_public_metadata_only(self):
        transport = github([
            ("/repos/acme/shop", 200, {"full_name": "acme/shop", "default_branch": "develop", "private": False,
                                       "description": "Shop"}),
            ("/repos/acme/shop/contents/", 200, [{"name": "e2e", "type": "dir"}, {"name": "package.json",
                                                                                   "type": "file"}]),
            ("/repos/acme/shop/contents/package.json", 200, json.dumps({"devDependencies": {"@playwright/test": "1"}})),
        ])
        result = await rp.read_repository("acme/shop", transport=transport)
        self.assertEqual(result["default_branch"], "develop")
        self.assertEqual(result["detected_frameworks"], ["playwright"])
        self.assertEqual(result["folders"]["playwright"], "e2e/prd-test-agent")
        self.assertEqual(result["url"], "https://github.com/acme/shop")

    async def test_results_are_cached(self):
        calls = []

        def handler(request):
            calls.append(request.url.path)
            if request.url.path == "/repos/acme/shop":
                return httpx.Response(200, json={"full_name": "acme/shop", "default_branch": "main"})
            return httpx.Response(200, json=[])
        transport = httpx.MockTransport(handler)
        await rp.read_repository("acme/shop", transport=transport)
        await rp.read_repository("ACME/shop", transport=transport)
        self.assertEqual(len(calls), 2)

    async def test_missing_private_and_rate_limited(self):
        for routes, status in [([], 404), ([("/repos/acme/shop", 200, {"private": True})], 404),
                               ([("/repos/acme/shop", 403, {})], 429)]:
            rp._cache.clear()
            with self.assertRaises(HTTPException) as caught:
                await rp.read_repository("acme/shop", transport=github(routes))
            self.assertEqual(caught.exception.status_code, status)


class Route(unittest.IsolatedAsyncioTestCase):
    def request(self, origin):
        req = MagicMock()
        req.headers = {"origin": origin} if origin else {}
        return req

    async def test_only_the_review_page_may_ask(self):
        with patch.dict(os.environ, {"REVIEW_ORIGIN": "https://demo.example.com"}):
            with self.assertRaises(HTTPException) as caught:
                await rp.preview(rp.PreviewRequest(repository="acme/shop"), self.request("https://evil.example"))
            self.assertEqual(caught.exception.status_code, 403)

    async def test_links_are_parsed_and_bad_links_refused(self):
        with patch.dict(os.environ, {"REVIEW_ORIGIN": "https://demo.example.com"}), \
                patch.object(rp, "read_repository", new_callable=AsyncMock, return_value={"ok": True}) as read:
            await rp.preview(rp.PreviewRequest(repository="https://github.com/acme/shop.git"),
                             self.request("https://demo.example.com"))
            read.assert_called_once_with("acme/shop")
            with self.assertRaises(HTTPException) as caught:
                await rp.preview(rp.PreviewRequest(repository="https://gitlab.com/a/b"),
                                 self.request("https://demo.example.com"))
            self.assertEqual(caught.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
