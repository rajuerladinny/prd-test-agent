"""Connect GitHub: install the app, prove access, and hand out scoped tokens.

Routes (all behind the team sign-in):
- GET  /api/orchestration/github/status              connection state and repositories
- POST /api/orchestration/github/connect             start: returns GitHub's install URL
- GET  /api/orchestration/github/setup               GitHub returns here after install
- GET  /api/orchestration/github/callback            GitHub returns here after authorization
- POST /api/orchestration/github/installations/{id}/disconnect

The browser is always redirected back to the app with a short status code
(``?github=connected`` or ``?github=error&reason=...``), never with GitHub's text.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from . import github_app, storage
from .router import require_owner

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/orchestration/github", tags=["github-app"])


def enabled() -> bool:
    return os.getenv("ENABLE_GITHUB_APP", "false").lower() == "true"


def _config() -> github_app.AppConfig:
    if not enabled():
        raise HTTPException(404, "Connect GitHub is not enabled on this server")
    try:
        return github_app.load_config()
    except github_app.GitHubAppError as exc:
        raise HTTPException(503, str(exc)) from None


def _back(status: str, reason: str | None = None) -> RedirectResponse:
    query = f"?github={status}" + (f"&reason={reason}" if reason else "")
    return RedirectResponse("/" + query + "#workspace", status_code=303)


# --------------------------------------------------------------------------- storage helpers


def _store_state(nonce: str, owner: str, purpose: str, installation_id: int | None = None) -> None:
    with storage.connection() as conn:
        conn.execute("DELETE FROM orchestration_github_states WHERE expires_at < now() - interval '1 day'")
        conn.execute("""INSERT INTO orchestration_github_states (nonce, owner_id, purpose, installation_id, expires_at)
                     VALUES (%s, %s, %s, %s, now() + make_interval(secs => %s))""",
                     (nonce, owner, purpose, installation_id, github_app.STATE_SECONDS))


def _use_state(nonce: str, owner: str, purpose: str) -> dict | None:
    """Mark the state used. Returns None if it was unknown, used, expired or someone else's."""
    with storage.connection() as conn:
        return conn.execute("""UPDATE orchestration_github_states SET used_at = now()
                            WHERE nonce=%s AND owner_id=%s AND purpose=%s AND used_at IS NULL AND expires_at > now()
                            RETURNING installation_id""", (nonce, owner, purpose)).fetchone()


def active_installations(owner: str) -> list[dict]:
    with storage.connection() as conn:
        return conn.execute("""SELECT installation_id, account_login, account_type, connected_by, connected_at
                            FROM orchestration_github_installations
                            WHERE owner_id=%s AND revoked_at IS NULL ORDER BY connected_at""", (owner,)).fetchall()


def _mark_revoked(owner: str, installation_id: int) -> None:
    with storage.connection() as conn:
        conn.execute("""UPDATE orchestration_github_installations SET revoked_at = now()
                     WHERE owner_id=%s AND installation_id=%s AND revoked_at IS NULL""", (owner, installation_id))


# --------------------------------------------------------------------------- tokens for other services


async def repository_token(owner: str, repository: str, permissions: dict[str, str]) -> str | None:
    """A short-lived token for one connected repository, or None if it is not connected.

    The token is narrowed to this repository and these permissions and is never stored.
    """
    if not enabled() or github_app.config_problems():
        return None
    cfg = github_app.load_config()
    wanted = repository.lower()
    for row in active_installations(owner):
        installation_id = int(row["installation_id"])
        try:
            names = await github_app.installation_repositories(cfg, installation_id)
        except github_app.InstallationRevoked:
            _mark_revoked(owner, installation_id)
            continue
        if wanted in {name.lower() for name in names}:
            return await github_app.installation_token(cfg, installation_id, permissions, repository)
    return None


# --------------------------------------------------------------------------- routes


class ConnectResponse(BaseModel):
    url: str


@router.get("/status")
async def status(owner: str = Depends(require_owner)):
    """Whether Connect GitHub is available, and which repositories are connected."""
    if not enabled():
        return {"enabled": False, "configured": False, "missing": [], "installations": []}
    missing = github_app.config_problems()
    if missing:
        return {"enabled": True, "configured": False, "missing": missing, "installations": []}
    cfg = github_app.load_config()
    result = []
    for row in active_installations(owner):
        installation_id = int(row["installation_id"])
        entry = {"installation_id": installation_id, "account": row["account_login"],
                 "account_type": row["account_type"], "connected_by": row["connected_by"],
                 "connected_at": row["connected_at"].isoformat() if hasattr(row["connected_at"], "isoformat")
                 else str(row["connected_at"]),
                 "manage_url": github_app.manage_url(cfg, installation_id), "repositories": [], "error": None}
        try:
            entry["repositories"] = await github_app.installation_repositories(cfg, installation_id)
        except github_app.InstallationRevoked:
            _mark_revoked(owner, installation_id)
            continue
        except github_app.GitHubAppError as exc:
            entry["error"] = str(exc)
        except Exception as exc:  # network trouble: show the account, say the list is unavailable
            log.warning("Listing repositories failed: %s", type(exc).__name__)
            entry["error"] = "GitHub could not be reached. Try again."
        result.append(entry)
    return {"enabled": True, "configured": True, "missing": [], "installations": result}


@router.post("/connect", response_model=ConnectResponse)
def connect(owner: str = Depends(require_owner)):
    """Start connecting: a single-use, signed state and GitHub's install page."""
    cfg = _config()
    state, nonce = github_app.new_state(cfg, owner, "install")
    _store_state(nonce, owner, "install")
    return ConnectResponse(url=github_app.install_url(cfg, state))


@router.get("/setup")
def setup(owner: str = Depends(require_owner), state: str | None = Query(default=None, max_length=600),
          installation_id: int | None = Query(default=None, ge=1),
          setup_action: str | None = Query(default=None, max_length=20)):
    """GitHub returns here after the install page. Nothing is trusted yet: ask the person to authorize."""
    cfg = _config()
    if setup_action == "request":
        return _back("requested")  # an organisation owner must approve the install first
    try:
        payload = github_app.read_state(cfg, state, owner, "install")
    except github_app.GitHubAppError:
        return _back("error", "state")
    if _use_state(payload["n"], owner, "install") is None or installation_id is None:
        return _back("error", "state")
    next_state, nonce = github_app.new_state(cfg, owner, "authorize", installation_id)
    _store_state(nonce, owner, "authorize", installation_id)
    return RedirectResponse(github_app.authorize_url(cfg, next_state), status_code=303)


@router.get("/callback")
async def callback(owner: str = Depends(require_owner), code: str | None = Query(default=None, max_length=200),
                   state: str | None = Query(default=None, max_length=600),
                   error: str | None = Query(default=None, max_length=100)):
    """Bind the installation only if this person's own GitHub account can access it."""
    cfg = _config()
    if error:
        return _back("error", "denied")
    try:
        payload = github_app.read_state(cfg, state, owner, "authorize")
    except github_app.GitHubAppError:
        return _back("error", "state")
    used = _use_state(payload["n"], owner, "authorize")
    installation_id = payload.get("i")
    if used is None or installation_id is None or int(used["installation_id"] or 0) != int(installation_id):
        return _back("error", "state")
    try:
        user_token = await github_app.exchange_code(cfg, code or "")
        login, installations = await github_app.user_installations(user_token)
    except github_app.GitHubAppError:
        return _back("error", "github")
    except Exception as exc:
        log.warning("GitHub authorization failed: %s", type(exc).__name__)
        return _back("error", "network")
    finally:
        user_token = ""  # discarded; never stored
    found = installations.get(int(installation_id))
    if not found or not login:
        return _back("error", "not_yours")
    account = found.get("account") or {}
    with storage.connection() as conn:
        conn.execute("""INSERT INTO orchestration_github_installations
                     (owner_id, installation_id, account_login, account_type, connected_by)
                     VALUES (%s, %s, %s, %s, %s)
                     ON CONFLICT (owner_id, installation_id) DO UPDATE SET account_login=excluded.account_login,
                     account_type=excluded.account_type, connected_by=excluded.connected_by,
                     connected_at=now(), revoked_at=NULL""",
                     (owner, int(installation_id), str(account.get("login", "unknown"))[:100],
                      str(account.get("type", "User"))[:20], login[:100]))
    log.info("GitHub installation connected at %s", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return _back("connected")


@router.post("/installations/{installation_id}/disconnect", status_code=204)
def disconnect(installation_id: int, owner: str = Depends(require_owner)):
    """Stop using this installation here. To remove access entirely, uninstall the app on GitHub."""
    _mark_revoked(owner, installation_id)
