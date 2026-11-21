"""Discover the completed CI producer; the report API independently verifies it."""
import asyncio
import json
import os
from pathlib import Path

import httpx


async def main():
    repo, sha = os.environ["GITHUB_REPOSITORY"], os.environ["PRODUCER_SHA"]
    base = f"https://api.github.com/repos/{repo}/actions"
    async with httpx.AsyncClient(timeout=10,trust_env=False,follow_redirects=False,
                                 headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"]}) as client:
        for _ in range(90):
            reply = await client.get(base+"/runs",params={"head_sha":sha,"event":"push"})
            reply.raise_for_status()
            runs = [r for r in reply.json()["workflow_runs"] if r["path"]==".github/workflows/workspace-producer.yml"
                    and r["head_branch"]==os.environ["PRODUCER_BRANCH"]]
            if runs and runs[0]["status"]=="completed":
                run = runs[0]
                break
            await asyncio.sleep(4)
        else:
            raise RuntimeError("Workspace producer did not complete.")
        if run["conclusion"] != "success":
            raise RuntimeError(f"Workspace producer failed: {run['id']}")
        artifacts=await client.get(base+f"/runs/{run['id']}/artifacts")
        artifacts.raise_for_status()
        artifact, = artifacts.json()["artifacts"]
        Path("workspace-evidence.json").write_text(json.dumps({
            "run_id":run["id"],"workflow_id":run["workflow_id"],"artifact_id":artifact["id"]}))


if __name__ == "__main__":
    asyncio.run(main())
