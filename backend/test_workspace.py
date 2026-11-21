import os
import unittest
from unittest.mock import patch, MagicMock, AsyncMock
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.private_demo_auth import PrivateDemoAuth
from backend.workspace import router
from backend.orchestration.router import router as orchestration
from backend.orchestration.verified_artifact import VerifiedArtifactReport


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.settings = patch.dict(os.environ,{
            "PRIVATE_DEMO_AUTH":"true","DEMO_USERNAME":"test","DEMO_PASSWORD":"test-password",
            "ENABLE_ORCHESTRATION":"true","ORCHESTRATION_API_TOKEN":"owner-service-token",
            "ORCHESTRATION_RUNNER_READ_TOKEN":"runner-service-token"})
        self.settings.start()
        self.addCleanup(self.settings.stop)
        app = FastAPI()
        app.include_router(router)
        app.include_router(orchestration)
        app.add_middleware(PrivateDemoAuth)
        self.client = TestClient(app)
        self.auth = ("test","test-password")
        self.origin = {"Origin":"http://127.0.0.1:4173"}

    def test_private_browser_auth_and_owner_query(self):
        with patch("backend.workspace.storage.connection") as connect:
            conn = connect.return_value.__enter__.return_value
            conn.execute.return_value.fetchall.return_value = []
            self.assertEqual(self.client.get("/api/workspace/runs").status_code,401)
            response = self.client.get("/api/workspace/runs",auth=self.auth)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json(),[])
            self.assertEqual(conn.execute.call_args.args[1],("trusted-team",))
            self.assertEqual(response.headers["cache-control"],"no-store")

    def test_basic_post_requires_same_origin(self):
        path = "/api/orchestration/runs"
        body = {"prd":"## Acceptance criteria\n- Login works"}
        self.assertEqual(self.client.post(path,auth=self.auth,json=body).status_code,403)
        self.assertEqual(self.client.post(path,auth=self.auth,headers={"Origin":"https://foreign.example"},json=body).status_code,403)

    def test_runner_identity_cannot_enter_owner_workspace(self):
        self.assertEqual(self.client.get("/api/workspace/runs",
            headers={"Authorization":"Bearer runner-service-token"}).status_code,401)
        path = f"/api/orchestration/runs/{uuid4()}/cypress/approved-batch/" + "a"*40
        with patch("backend.orchestration.router.read_framework_batch_for_runner",return_value={"scenarios":[]}) as read:
            result = self.client.post(path,headers={"Authorization":"Bearer runner-service-token"},
                                      json={"scenario_ids":["REQ-001-POSITIVE"]})
            self.assertEqual(result.status_code,200)
            self.assertTrue(read.called)
            self.assertEqual(self.client.post(path,headers={"Authorization":"Bearer owner-service-token"},
                json={"scenario_ids":["REQ-001-POSITIVE"]}).status_code,401)

    def test_browser_cannot_supply_verified_outcomes(self):
        path = f"/api/workspace/runs/{uuid4()}/scenarios/REQ-001-POSITIVE/approved/" + "a"*40 + "/report"
        result = self.client.post(path,auth=self.auth,headers=self.origin,
            json={"workflow_run_id":1,"artifact_id":2,"passed":8})
        self.assertEqual(result.status_code,422)

    def test_report_is_persisted_only_after_server_verification(self):
        run_id = uuid4()
        receipt = VerifiedArtifactReport(repository="test/repo",revision="a"*40,workflow_id=1,
            workflow_run_id=2,run_attempt=1,artifact_id=3,artifact_name="test",archive_digest="sha256:"+"b"*64,
            framework="playwright",orchestration_run_id=run_id,producer_reported_outcomes={"passed":1})
        with patch("backend.workspace.get_run",return_value=MagicMock(framework="playwright")), \
             patch("backend.workspace.approved_playwright_report",new_callable=AsyncMock,return_value=receipt) as verify, \
             patch("backend.workspace.storage.connection") as conn:
            response=self.client.post(f"/api/workspace/runs/{run_id}/scenarios/REQ-001-POSITIVE/approved/"+ "a"*40 +"/report",
                auth=self.auth,headers=self.origin,json={"workflow_run_id":2,"artifact_id":3})
            self.assertEqual(response.status_code,200)
            verify.assert_awaited_once()
            self.assertTrue(conn.return_value.__enter__.return_value.execute.called)

    def test_report_conflict_with_another_scenario_is_not_silent(self):
        run_id = uuid4()
        receipt = VerifiedArtifactReport(repository="test/repo",revision="a"*40,workflow_id=1,
            workflow_run_id=2,run_attempt=1,artifact_id=3,artifact_name="test",archive_digest="sha256:"+"b"*64,
            framework="playwright",orchestration_run_id=run_id,producer_reported_outcomes={"passed":1})
        with patch("backend.workspace.get_run",return_value=MagicMock(framework="playwright")), \
             patch("backend.workspace.approved_playwright_report",new_callable=AsyncMock,return_value=receipt), \
             patch("backend.workspace.storage.connection") as conn:
            conn.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = None
            response=self.client.post(f"/api/workspace/runs/{run_id}/scenarios/REQ-001-POSITIVE/approved/"+ "a"*40 +"/report",
                auth=self.auth,headers=self.origin,json={"workflow_run_id":2,"artifact_id":3})
            self.assertEqual(response.status_code,409)
