import hashlib
import io
import json
import unittest
import zipfile
from uuid import UUID

import httpx
from backend.orchestration.verified_artifact import (
    EvidenceSelection, Producer, evidence_prefix, verified_artifact,
)

RUN = UUID("32b825b4-49b7-43fe-bc6a-5542bc15f4e5")
SCENARIOS = [{"scenario_id": "scenario-1", "requirement_id": "req-1"}]


class VerifiedArtifactTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.producer = Producer(repository="example/repo", workflow_id=17, revision="a"*40)
        self.selection = EvidenceSelection(workflow_run_id=20, artifact_id=31, framework="selenium")
        self.run = dict(id=20, workflow_id=17, head_sha="a"*40, repository={"full_name":"example/repo"},
                        head_repository={"full_name":"example/repo"}, status="completed", conclusion="failure",
                        event="push", run_attempt=1)
        self.name = evidence_prefix(RUN, "selenium", SCENARIOS) + "-a1"
        self.item = dict(id=31, name=self.name, expired=False, workflow_run={"id":20,"head_sha":"a"*40})
        self.location = "https://test.blob.core.windows.net/archive"
        self.pack(json.dumps({"results":[dict(SCENARIOS[0], status="failed")]}))

    def pack(self, body, name="results.json"):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(name, body)
        self.archive = buffer.getvalue()
        self.item.update(digest="sha256:"+hashlib.sha256(self.archive).hexdigest(),size_in_bytes=len(self.archive))

    async def report(self):
        def handler(request):
            if request.url.host != "api.github.com":
                self.assertEqual(str(request.url), "https://test.blob.core.windows.net/archive")
                self.assertNotIn("Authorization", request.headers)
                return httpx.Response(200, content=self.archive)
            self.assertEqual(request.headers["Authorization"], "Bearer test")
            if request.url.path.endswith("/runs/20"):
                return httpx.Response(200, json=self.run)
            if request.url.path.endswith("/artifacts/31"):
                return httpx.Response(200, json=self.item)
            self.assertTrue(request.url.path.endswith("/artifacts/31/zip"))
            return httpx.Response(302, headers={"Location":self.location})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await verified_artifact(client,self.producer,"test",RUN,self.selection,SCENARIOS)

    async def test_digest_and_mapping_only_promote_authenticated_producer_report(self):
        result = await self.report()
        self.assertTrue(result.artifact_contents_verified)
        self.assertEqual(result.producer_reported_outcomes["failed"], 1)
        self.assertFalse(result.generated_test_execution_verified)

    async def test_metadata_and_content_fail_closed(self):
        for field, value in [("digest","sha256:"+"0"*64),("expired",True),("name","other"),("size_in_bytes",1),
                             ("workflow_run",{"id":21}),("id",32)]:
            with self.subTest(field=field):
                old = self.item[field]
                self.item[field] = value
                with self.assertRaises(ValueError):
                    await self.report()
                self.item[field] = old

    async def test_untrusted_producer_and_storage(self):
        for field, value in [("workflow_id",19),("event","pull_request"),("head_sha","c"*40),
                             ("status","in_progress"),("run_attempt",2)]:
            old=self.run[field]
            self.run[field]=value
            with self.assertRaises(ValueError):
                await self.report()
            self.run[field]=old
        self.location = "https://unrelated.example/redirect"
        with self.assertRaises(ValueError):
            await self.report()

    async def test_archive_and_schema(self):
        for name, body in [("../results.json","{}"),("results.json",'{"results":[]}'),
                           ("results.json",'{"results":[],"results":[]}'),
                           ("results.json",'{"results":[{"scenario_id":"foreign","requirement_id":"req-1","status":"passed"}]}')]:
            self.pack(body,name)
            with self.assertRaises(ValueError):
                await self.report()
