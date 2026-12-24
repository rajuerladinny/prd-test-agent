"""GitHub App client: connect a team's repositories without sharing a personal token.

How a repository gets connected (M17):

1. The signed-in team clicks "Connect GitHub". The server issues a signed,
   single-use ``state`` and sends the browser to GitHub's install page, where
   the person picks which repositories the app may see.
2. GitHub returns to the setup URL with an ``installation_id``. That alone
   proves nothing: anyone can craft that URL. So the server checks the state,
   then asks the same person to authorize the app (OAuth).
3. With the short-lived user token from that authorization, the server asks
   GitHub which installations this person can access. Only if the new
   installation is in that list is it bound to the team. The user token is
   then discarded; it is never stored.

Afterwards every GitHub call uses an installation token that the server mints
on demand, narrowed to one repository and to the permissions the step needs,
valid for at most an hour and never written to the database or the browser.

This module is pure client code: no database access, no FastAPI.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

import httpx
import jwt

API = "https://api.github.com"
WEB = "https://github.com"
_REPO = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
STATE_SECONDS = 600

# The only permission sets the product ever asks for. Each call picks one.
READ_CODE = {"contents": "read", "metadata": "read"}
OPEN_PULL_REQUEST = {"contents": "write", "pull_requests": "write", "metadata": "read"}


class GitHubAppError(Exception):
    """A failure that is safe to show to the user: no tokens, keys or response bodies."""


class InstallationRevoked(GitHubAppError):
    """The app was uninstalled, suspended or lost access to the repository."""


def parse_repository(value: str) -> str:
    """Accept owner/name or a GitHub link and return owner/name.

    https://github.com/acme/shop, https://github.com/acme/shop.git,
    https://github.com/acme/shop/tree/main/src, git@github.com:acme/shop.git
    """
    text = (value or "").strip()
    if not text or len(text) > 300 or any(ord(c) < 33 for c in text):
        raise ValueError("Enter a GitHub repository link, for example https://github.com/owner/repo")
    if text.startswith("git@github.com:"):
        path = text[len("git@github.com:"):]
    elif "://" in text:
        parts = urlsplit(text)
        host = (parts.hostname or "").lower()
        if parts.scheme not in ("https", "http") or host not in ("github.com", "www.github.com") \
                or parts.username or parts.password or parts.port not in (None, 443):
            raise ValueError("Only github.com repository links are supported")
        path = parts.path.lstrip("/")
    elif text.lower().startswith(("github.com/", "www.github.com/")):
        path = text.split("/", 1)[1]
    else:
        path = text
    segments = [s for s in path.split("/") if s]
    if len(segments) < 2:
        raise ValueError("The link needs both the owner and the repository name")
    owner, name = segments[0], segments[1]
    if name.endswith(".git"):
        name = name[:-4]
    repository = f"{owner}/{name}"
    if not _REPO.fullmatch(repository) or name in (".", "..") or owner in (".", ".."):
        raise ValueError("That does not look like a GitHub repository")
    return repository


@dataclass(frozen=True)
class AppConfig:
    app_id: str
    slug: str
    client_id: str
    client_secret: str
    private_key: str
    homepage: str
    state_secret: bytes

    @property
    def callback_url(self) -> str:
        return f"{self.homepage}/api/orchestration/github/callback"

    @property
    def setup_url(self) -> str:
        return f"{self.homepage}/api/orchestration/github/setup"


def config_problems(env: dict[str, str] | None = None) -> list[str]:
    """Names of missing or invalid settings. Never includes values."""
    env = dict(os.environ) if env is None else env
    problems = [name for name in ("GITHUB_APP_ID", "GITHUB_APP_SLUG", "GITHUB_APP_CLIENT_ID",
                                  "GITHUB_APP_CLIENT_SECRET", "GITHUB_APP_PRIVATE_KEY", "GITHUB_APP_HOMEPAGE")
                if not env.get(name, "").strip()]
    if env.get("GITHUB_APP_ID", "").strip() and not env["GITHUB_APP_ID"].strip().isdigit():
        problems.append("GITHUB_APP_ID (must be the numeric App ID)")
    if env.get("GITHUB_APP_SLUG", "").strip() and not _SLUG.fullmatch(env["GITHUB_APP_SLUG"].strip()):
        problems.append("GITHUB_APP_SLUG (the app's URL name, e.g. prd-test-agent)")
    key = env.get("GITHUB_APP_PRIVATE_KEY", "")
    if key.strip() and "PRIVATE KEY" not in key:
        problems.append("GITHUB_APP_PRIVATE_KEY (paste the whole .pem file)")
    return problems


def load_config(env: dict[str, str] | None = None) -> AppConfig:
    from ..github_app_setup import homepage_origin

    env = dict(os.environ) if env is None else env
    problems = config_problems(env)
    if problems:
        raise GitHubAppError("GitHub App is not configured: " + ", ".join(problems))
    try:
        homepage = homepage_origin(env["GITHUB_APP_HOMEPAGE"].strip())
    except ValueError as exc:
        raise GitHubAppError(str(exc)) from None
    secret = env.get("GITHUB_APP_STATE_SECRET", "").strip() or env["GITHUB_APP_CLIENT_SECRET"].strip()
    return AppConfig(
        app_id=env["GITHUB_APP_ID"].strip(),
        slug=env["GITHUB_APP_SLUG"].strip(),
        client_id=env["GITHUB_APP_CLIENT_ID"].strip(),
        client_secret=env["GITHUB_APP_CLIENT_SECRET"].strip(),
        # Hosting dashboards often store multi-line secrets with literal \n.
        private_key=env["GITHUB_APP_PRIVATE_KEY"].replace("\\n", "\n").strip(),
        homepage=homepage,
        state_secret=hashlib.sha256(b"prd-test-agent/github-state/" + secret.encode()).digest(),
    )


# --------------------------------------------------------------------------- state


def new_state(cfg: AppConfig, owner: str, purpose: str, installation_id: int | None = None,
              now: float | None = None) -> tuple[str, str]:
    """Return (state, nonce). The nonce is stored server-side so the state works once."""
    nonce = secrets.token_urlsafe(18)
    payload = {"o": owner, "p": purpose, "n": nonce, "e": int((now or time.time()) + STATE_SECONDS)}
    if installation_id is not None:
        payload["i"] = int(installation_id)
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    sig = hmac.new(cfg.state_secret, body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}", nonce


def read_state(cfg: AppConfig, state: str | None, owner: str, purpose: str,
               now: float | None = None) -> dict:
    """Check signature, owner, purpose and expiry. Single use is enforced by the caller."""
    message = "This GitHub connection link is not valid. Start again from Connect GitHub."
    if not state or len(state) > 600 or state.count(".") != 1:
        raise GitHubAppError(message)
    body, sig = state.split(".")
    expected = hmac.new(cfg.state_secret, body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise GitHubAppError(message)
    try:
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (ValueError, json.JSONDecodeError):
        raise GitHubAppError(message) from None
    if payload.get("o") != owner or payload.get("p") != purpose:
        raise GitHubAppError(message)
    if int(payload.get("e", 0)) < (now or time.time()):
        raise GitHubAppError("This GitHub connection link has expired. Start again from Connect GitHub.")
    return payload


# --------------------------------------------------------------------------- URLs


def install_url(cfg: AppConfig, state: str) -> str:
    return f"{WEB}/apps/{cfg.slug}/installations/new?{urlencode({'state': state})}"


def authorize_url(cfg: AppConfig, state: str) -> str:
    return f"{WEB}/login/oauth/authorize?" + urlencode({
        "client_id": cfg.client_id, "redirect_uri": cfg.callback_url, "state": state,
        "allow_signup": "false"})


def manage_url(cfg: AppConfig, installation_id: int) -> str:
    return f"{WEB}/settings/installations/{int(installation_id)}"


# --------------------------------------------------------------------------- GitHub calls


def app_jwt(cfg: AppConfig, now: float | None = None) -> str:
    issued = int(now or time.time()) - 60  # allow for clock drift
    try:
        return jwt.encode({"iat": issued, "exp": issued + 540, "iss": cfg.app_id},
                          cfg.private_key, algorithm="RS256")
    except (ValueError, TypeError, jwt.PyJWTError):
        raise GitHubAppError("The GitHub App private key could not be read") from None


def _client(transport: httpx.AsyncBaseTransport | None, token: str | None = None,
            scheme: str = "Bearer") -> httpx.AsyncClient:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "prd-test-agent"}
    if token:
        headers["Authorization"] = f"{scheme} {token}"
    return httpx.AsyncClient(timeout=20.0, follow_redirects=False, trust_env=False,
                             headers=headers, transport=transport)


def _json(response: httpx.Response, action: str) -> dict | list:
    if response.status_code in (401, 403, 404):
        raise InstallationRevoked(f"GitHub refused to {action}. The app may have been uninstalled "
                                  "or no longer has access to this repository.")
    if response.status_code >= 400:
        raise GitHubAppError(f"GitHub could not {action} (HTTP {response.status_code}).")
    try:
        return response.json()
    except ValueError:
        raise GitHubAppError(f"GitHub returned an unexpected answer while trying to {action}.") from None


async def exchange_code(cfg: AppConfig, code: str,
                        transport: httpx.AsyncBaseTransport | None = None) -> str:
    """Trade the OAuth code for a short-lived user token (used once, then discarded)."""
    if not code or len(code) > 200 or not re.fullmatch(r"[A-Za-z0-9_-]+", code):
        raise GitHubAppError("GitHub did not return a valid authorization code.")
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=False, trust_env=False,
                                 transport=transport, headers={"Accept": "application/json"}) as client:
        response = await client.post(f"{WEB}/login/oauth/access_token", data={
            "client_id": cfg.client_id, "client_secret": cfg.client_secret,
            "code": code, "redirect_uri": cfg.callback_url})
    data = _json(response, "confirm the authorization")
    token = data.get("access_token") if isinstance(data, dict) else None
    if not token:
        raise GitHubAppError("GitHub did not confirm the authorization. Try connecting again.")
    return str(token)


async def user_installations(user_token: str,
                             transport: httpx.AsyncBaseTransport | None = None) -> tuple[str, dict[int, dict]]:
    """(the person's GitHub login, installations of this app they can access, by id)."""
    async with _client(transport, user_token) as client:
        user = _json(await client.get(f"{API}/user"), "read your GitHub account")
        found: dict[int, dict] = {}
        for page in range(1, 6):
            data = _json(await client.get(f"{API}/user/installations",
                                          params={"per_page": 100, "page": page}), "list your installations")
            items = data.get("installations", []) if isinstance(data, dict) else []
            for item in items:
                found[int(item["id"])] = item
            if len(items) < 100:
                break
    return str(user.get("login", "")), found


async def installation_token(cfg: AppConfig, installation_id: int, permissions: dict[str, str],
                             repository: str | None = None,
                             transport: httpx.AsyncBaseTransport | None = None) -> str:
    """Mint a token for one installation, narrowed to one repository and only these permissions."""
    body: dict = {"permissions": permissions}
    if repository is not None:
        if not _REPO.fullmatch(repository):
            raise GitHubAppError("Invalid repository")
        body["repositories"] = [repository.split("/", 1)[1]]
    async with _client(transport, app_jwt(cfg)) as client:
        data = _json(await client.post(f"{API}/app/installations/{int(installation_id)}/access_tokens",
                                       json=body), "issue an access token")
    token = data.get("token") if isinstance(data, dict) else None
    if not token:
        raise GitHubAppError("GitHub did not issue an access token.")
    return str(token)


async def installation_repositories(cfg: AppConfig, installation_id: int,
                                    transport: httpx.AsyncBaseTransport | None = None) -> list[str]:
    """owner/name of every repository the installation can see."""
    token = await installation_token(cfg, installation_id, {"metadata": "read"}, transport=transport)
    names: list[str] = []
    async with _client(transport, token) as client:
        for page in range(1, 11):
            data = _json(await client.get(f"{API}/installation/repositories",
                                          params={"per_page": 100, "page": page}), "list repositories")
            items = data.get("repositories", []) if isinstance(data, dict) else []
            names += [str(item["full_name"]) for item in items if item.get("full_name")]
            if len(items) < 100:
                break
    return sorted(names, key=str.lower)
