"""Owner-only GitHub App registration planning; no authentication or GitHub writes."""
import ipaddress
import os
import re
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from .orchestration.router import require_owner

router = APIRouter(prefix="/api/orchestration/github-app", tags=["github-app-setup"])
Profile = Literal["read", "writeback"]
_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def homepage_origin(value: str) -> str:
    """Accept an explicit HTTPS DNS origin; never derive URLs from request headers."""
    message = "Configure GITHUB_APP_HOMEPAGE as an HTTPS origin with a DNS hostname."
    if not value or len(value) > 2048 or any(ord(char) <= 32 or ord(char) == 127 for char in value):
        raise ValueError(message)
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or ""
        port = parsed.port
        if (parsed.scheme != "https" or parsed.username is not None or parsed.password is not None
                or port not in (None, 443) or parsed.path not in ("", "/")
                or parsed.query or parsed.fragment or len(host) > 253
                or "." not in host or not all(_LABEL.fullmatch(part) for part in host.split("."))
                or host.endswith(".localhost")):
            raise ValueError(message)
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError(message)
    except ValueError:
        raise ValueError(message) from None
    return "https://" + host.lower()


def setup_plan(homepage: str, profile: Profile = "read") -> dict:
    if profile not in ("read", "writeback"):
        raise ValueError("Choose read or writeback permissions.")
    origin = homepage_origin(homepage)
    permissions = {"metadata": "read", "contents": "read", "actions": "read"}
    if profile == "writeback":
        permissions.update({"contents": "write", "pull_requests": "write"})
    return {
        "stage": "registration_planning_only",
        "profile": profile,
        "registration_flow_implemented": False,
        "installation_authentication_implemented": False,
        "manifest": {
            "name": "PRD Test Agent",
            "url": origin,
            "description": "Human-reviewed requirement tests and execution evidence.",
            "public": False,
            "default_permissions": permissions,
            "default_events": [],
            "request_oauth_on_install": False,
        },
        "guidance": [
            "Use selected repositories when installing the app.",
            "The read profile supports code and Actions evidence reads.",
            "The writeback profile adds contents and pull-request write permissions.",
            "This preview does not register an app or grant repository access.",
            "Keep private keys, client secrets and installation tokens on the server.",
        ],
    }


@router.get("/setup")
def github_app_setup(profile: Profile = "read", owner: str = Depends(require_owner)):
    """Protected planning endpoint. No credentials, callbacks, token minting or outbound requests."""
    if os.getenv("ENABLE_GITHUB_APP_SETUP", "false").lower() != "true":
        raise HTTPException(404, "GitHub App setup planning is disabled")
    try:
        return setup_plan(os.getenv("GITHUB_APP_HOMEPAGE", ""), profile)
    except ValueError as exc:
        raise HTTPException(503, str(exc)) from exc
