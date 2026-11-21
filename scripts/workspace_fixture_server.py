"""Deterministic run identity for disposable CI workspace browser tests only."""
import os
from uuid import NAMESPACE_URL, uuid5
from unittest.mock import patch

import uvicorn
from backend.orchestration import service


if __name__ == "__main__":
    identity = uuid5(NAMESPACE_URL, os.environ["GITHUB_REPOSITORY"] + "/" + os.environ["WORKSPACE_REVISION"] + "/workspace-fixture")
    with patch.object(service, "uuid4", return_value=identity):
        uvicorn.run("backend.app:app", host="127.0.0.1", port=4173)
