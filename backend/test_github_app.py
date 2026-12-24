"""M17 Connect GitHub: app client and the install → authorize → bind flow."""
import json
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from backend.orchestration import github_app, github_app_service

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                        serialization.NoEncryption()).decode()
ENV = {
    "ENABLE_GITHUB_APP": "true",
    "GITHUB_APP_ID": "12345",
    "GITHUB_APP_SLUG": "prd-test-agent",
    "GITHUB_APP_CLIENT_ID": "Iv1.client",
    "GITHUB_APP_CLIENT_SECRET": "client-secret-value",
    "GITHUB_APP_PRIVATE_KEY": PEM.replace("\n", "\\n"),  # as hosting dashboards store it
    "GITHUB_APP_HOMEPAGE": "https://agent.example.com",
}


def cfg():
    return github_app.load_config(ENV)


class RepositoryLinks(unittest.TestCase):
    def test_accepts_the_ways_people_paste_a_repository(self):
        for link in ["acme/shop", "https://github.com/acme/shop", "https://github.com/acme/shop.git",
                     "https://www.github.com/acme/shop/tree/main/src", "github.com/acme/shop/",
                     "git@github.com:acme/shop.git", "  https://github.com/acme/shop  "]:
            self.assertEqual(github_app.parse_repository(link), "acme/shop", link)

    def test_refuses_other_hosts_and_broken_links(self):
        for link in ["", "acme", "https://gitlab.com/acme/shop", "https://github.com/acme",
                     "https://user:pw@github.com/acme/shop", "https://github.com:8443/acme/shop",
                     "ftp://github.com/acme/shop", "acme/../shop", "acme/sh op", "https://github.com/../x"]:
            with self.assertRaises(ValueError, msg=link):
                github_app.parse_repository(link)


class Configuration(unittest.TestCase):
    def test_lists_missing_settings_by_name_only(self):
        problems = github_app.config_problems({"GITHUB_APP_ID": "abc", "GITHUB_APP_PRIVATE_KEY": "secret-ish"})
        text = json.dumps(problems)
        self.assertIn("GITHUB_APP_SLUG", text)
        self.assertIn("numeric App ID", text)
        self.assertIn("whole .pem", text)
        self.assertNotIn("secret-ish", text)

    def test_loads_and_derives_urls_from_the_configured_homepage(self):
        config = cfg()
        self.assertEqual(config.callback_url, "https://agent.example.com/api/orchestration/github/callback")
        self.assertIn("BEGIN PRIVATE KEY", config.private_key)
        with self.assertRaises(github_app.GitHubAppError):
            github_app.load_config({**ENV, "GITHUB_APP_HOMEPAGE": "http://localhost:4173"})


class States(unittest.TestCase):
    def test_round_trip_and_binding(self):
        state, nonce = github_app.new_state(cfg(), "trusted-team", "authorize", 99, now=1000)
        payload = github_app.read_state(cfg(), state, "trusted-team", "authorize", now=1100)
        self.assertEqual((payload["n"], payload["i"]), (nonce, 99))
        for owner, purpose, now in [("other-team", "authorize", 1100), ("trusted-team", "install", 1100)]:
            with self.assertRaises(github_app.GitHubAppError):
                github_app.read_state(cfg(), state, owner, purpose, now=now)
        with self.assertRaises(github_app.GitHubAppError):
            github_app.read_state(cfg(), state, "trusted-team", "authorize", now=1000 + 601)

    def test_tampered_or_foreign_states_are_refused(self):
        state, _ = github_app.new_state(cfg(), "trusted-team", "install")
        body, sig = state.split(".")
        forged_body = body[:-2] + ("AA" if body[-2:] != "AA" else "BB")
        other = github_app.load_config({**ENV, "GITHUB_APP_CLIENT_SECRET": "different"})
        for bad in [f"{forged_body}.{sig}", f"{body}.{'0' * 64}", "", None, "a.b.c"]:
            with self.assertRaises(github_app.GitHubAppError):
                github_app.read_state(cfg(), bad, "trusted-team", "install")
        with self.assertRaises(github_app.GitHubAppError):
            github_app.read_state(other, state, "trusted-team", "install")


class Urls(unittest.TestCase):
    def test_install_and_authorize_urls(self):
        install = urlsplit(github_app.install_url(cfg(), "s1"))
        self.assertEqual((install.netloc, install.path), ("github.com", "/apps/prd-test-agent/installations/new"))
        self.assertEqual(parse_qs(install.query)["state"], ["s1"])
        auth = parse_qs(urlsplit(github_app.authorize_url(cfg(), "s2")).query)
        self.assertEqual(auth["client_id"], ["Iv1.client"])
        self.assertEqual(auth["redirect_uri"], ["https://agent.example.com/api/orchestration/github/callback"])
        self.assertNotIn("client_secret", auth)


class AppJwt(unittest.TestCase):
    def test_signed_with_the_private_key_for_this_app(self):
        token = github_app.app_jwt(cfg(), now=2_000_000_000)
        claims = jwt.decode(token, KEY.public_key(), algorithms=["RS256"], options={"verify_exp": False, "verify_iat": False})
        self.assertEqual(claims["iss"], "12345")
        self.assertLessEqual(claims["exp"] - claims["iat"], 600)

    def test_bad_key_gives_a_safe_error(self):
        broken = github_app.load_config({**ENV, "GITHUB_APP_PRIVATE_KEY": "-----BEGIN PRIVATE KEY-----\nnope\n"
                                                                           "-----END PRIVATE KEY-----"})
        with self.assertRaises(github_app.GitHubAppError) as caught:
            github_app.app_jwt(broken)
        self.assertNotIn("nope", str(caught.exception))


class GitHubCalls(unittest.IsolatedAsyncioTestCase):
    async def test_installation_token_is_narrowed_to_one_repository_and_permission_set(self):
        seen = {}

        def handler(request):
            seen["url"], seen["auth"], seen["body"] = str(request.url), request.headers["authorization"], \
                json.loads(request.content)
            return httpx.Response(201, json={"token": "ghs_short_lived"})
        token = await github_app.installation_token(cfg(), 77, github_app.OPEN_PULL_REQUEST, "acme/shop",
                                                    transport=httpx.MockTransport(handler))
        self.assertEqual(token, "ghs_short_lived")
        self.assertEqual(seen["url"], "https://api.github.com/app/installations/77/access_tokens")
        self.assertTrue(seen["auth"].startswith("Bearer ey"))  # the app JWT
        self.assertEqual(seen["body"], {"permissions": github_app.OPEN_PULL_REQUEST, "repositories": ["shop"]})

    async def test_uninstalled_app_is_reported_as_revoked(self):
        transport = httpx.MockTransport(lambda request: httpx.Response(404, json={"message": "Not Found"}))
        with self.assertRaises(github_app.InstallationRevoked):
            await github_app.installation_token(cfg(), 77, github_app.READ_CODE, "acme/shop", transport=transport)

    async def test_repositories_are_listed_across_pages(self):
        def handler(request):
            if request.url.path.endswith("/access_tokens"):
                return httpx.Response(201, json={"token": "t"})
            page = int(request.url.params["page"])
            names = [f"acme/r{i:03d}" for i in range(100)] if page == 1 else ["acme/last"]
            return httpx.Response(200, json={"repositories": [{"full_name": n} for n in names]})
        names = await github_app.installation_repositories(cfg(), 5, transport=httpx.MockTransport(handler))
        self.assertEqual(len(names), 101)
        self.assertIn("acme/last", names)

    async def test_code_exchange_and_user_installations(self):
        def handler(request):
            if request.url.host == "github.com":
                form = parse_qs(request.content.decode())
                self.assertEqual(form["client_secret"], ["client-secret-value"])
                return httpx.Response(200, json={"access_token": "ghu_user"})
            if request.url.path == "/user":
                return httpx.Response(200, json={"login": "raju"})
            return httpx.Response(200, json={"installations": [{"id": 77, "account": {"login": "acme"}}]})
        transport = httpx.MockTransport(handler)
        token = await github_app.exchange_code(cfg(), "abc123", transport=transport)
        login, found = await github_app.user_installations(token, transport=transport)
        self.assertEqual((token, login, list(found)), ("ghu_user", "raju", [77]))

    async def test_refused_code_and_odd_codes(self):
        transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"error": "bad_verification_code"}))
        with self.assertRaises(github_app.GitHubAppError):
            await github_app.exchange_code(cfg(), "abc", transport=transport)
        with self.assertRaises(github_app.GitHubAppError):
            await github_app.exchange_code(cfg(), "a b<script>", transport=transport)


def database(rows=None):
    """A storage.connection() stand-in whose execute().fetchone()/fetchall() return the given rows."""
    conn = MagicMock()
    conn.__enter__.return_value = conn
    result = MagicMock()
    result.fetchone.return_value = (rows or {}).get("one")
    result.fetchall.return_value = (rows or {}).get("all", [])
    conn.execute.return_value = result
    return conn


class ConnectFlow(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        patcher = patch.dict(os.environ, ENV)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_connect_stores_a_single_use_state_and_points_to_github(self):
        conn = database()
        with patch.object(github_app_service.storage, "connection", return_value=conn):
            response = github_app_service.connect("trusted-team")
        self.assertTrue(response.url.startswith("https://github.com/apps/prd-test-agent/installations/new?state="))
        insert = [c for c in conn.execute.call_args_list if "INSERT INTO orchestration_github_states" in c.args[0]]
        self.assertEqual(insert[0].args[1][1:3], ("trusted-team", "install"))

    def test_setup_never_trusts_installation_id_alone(self):
        state, nonce = github_app.new_state(cfg(), "trusted-team", "install")
        with patch.object(github_app_service.storage, "connection", return_value=database({"one": {"x": 1}})):
            response = github_app_service.setup("trusted-team", state, 77, "install")
        self.assertEqual(response.status_code, 303)
        target = urlsplit(response.headers["location"])
        self.assertEqual((target.netloc, target.path), ("github.com", "/login/oauth/authorize"))

    def test_setup_with_reused_or_forged_state_goes_back_with_an_error(self):
        state, _ = github_app.new_state(cfg(), "trusted-team", "install")
        with patch.object(github_app_service.storage, "connection", return_value=database({"one": None})):
            reused = github_app_service.setup("trusted-team", state, 77, "install")
        forged = github_app_service.setup("trusted-team", "x.y", 77, "install")
        for response in (reused, forged):
            self.assertEqual(response.headers["location"], "/?github=error&reason=state#workspace")

    def test_organisation_approval_pending(self):
        response = github_app_service.setup("trusted-team", None, None, "request")
        self.assertIn("github=requested", response.headers["location"])

    async def test_callback_binds_only_installations_the_person_can_access(self):
        state, _ = github_app.new_state(cfg(), "trusted-team", "authorize", 77)
        for installations, expected in [({77: {"account": {"login": "acme", "type": "Organization"}}}, "connected"),
                                        ({12: {"account": {"login": "someone-else"}}}, "error&reason=not_yours")]:
            conn = database({"one": {"installation_id": 77}})
            with patch.object(github_app_service.storage, "connection", return_value=conn), \
                    patch.object(github_app, "exchange_code", new_callable=AsyncMock, return_value="ghu_user"), \
                    patch.object(github_app, "user_installations", new_callable=AsyncMock,
                                 return_value=("raju", installations)):
                response = await github_app_service.callback("trusted-team", "code123", state, None)
            self.assertIn(f"github={expected}", response.headers["location"])
            binds = [c for c in conn.execute.call_args_list
                     if "INSERT INTO orchestration_github_installations" in c.args[0]]
            self.assertEqual(len(binds), 1 if expected == "connected" else 0)
            if binds:
                self.assertEqual(binds[0].args[1], ("trusted-team", 77, "acme", "Organization", "raju"))
                self.assertNotIn("ghu_user", json.dumps([str(c) for c in conn.execute.call_args_list]))

    async def test_callback_refuses_a_state_for_a_different_installation(self):
        state, _ = github_app.new_state(cfg(), "trusted-team", "authorize", 77)
        with patch.object(github_app_service.storage, "connection",
                          return_value=database({"one": {"installation_id": 88}})), \
                patch.object(github_app, "exchange_code", new_callable=AsyncMock) as exchange:
            response = await github_app_service.callback("trusted-team", "code123", state, None)
        self.assertIn("reason=state", response.headers["location"])
        exchange.assert_not_awaited()

    async def test_callback_when_person_declines(self):
        response = await github_app_service.callback("trusted-team", None, None, "access_denied")
        self.assertIn("reason=denied", response.headers["location"])

    async def test_repository_token_only_for_connected_repositories(self):
        rows = {"all": [{"installation_id": 77, "account_login": "acme", "account_type": "Organization",
                         "connected_by": "raju", "connected_at": "now"}]}
        with patch.object(github_app_service.storage, "connection", return_value=database(rows)), \
                patch.object(github_app, "installation_repositories", new_callable=AsyncMock,
                             return_value=["acme/Shop"]), \
                patch.object(github_app, "installation_token", new_callable=AsyncMock, return_value="ghs_x") as mint:
            self.assertEqual(await github_app_service.repository_token(
                "trusted-team", "acme/shop", github_app.READ_CODE), "ghs_x")
            self.assertIsNone(await github_app_service.repository_token(
                "trusted-team", "acme/other", github_app.READ_CODE))
        self.assertEqual(mint.await_args.args[1:4], (77, github_app.READ_CODE, "acme/shop"))

    async def test_uninstalled_app_is_marked_revoked_and_skipped(self):
        conn = database({"all": [{"installation_id": 77, "account_login": "acme", "account_type": "User",
                                  "connected_by": "raju", "connected_at": "now"}]})
        with patch.object(github_app_service.storage, "connection", return_value=conn), \
                patch.object(github_app, "installation_repositories", new_callable=AsyncMock,
                             side_effect=github_app.InstallationRevoked("gone")):
            self.assertIsNone(await github_app_service.repository_token("trusted-team", "acme/shop",
                                                                        github_app.READ_CODE))
        self.assertTrue(any("revoked_at = now()" in c.args[0] for c in conn.execute.call_args_list))

    async def test_disabled_feature_hands_out_nothing(self):
        with patch.dict(os.environ, {"ENABLE_GITHUB_APP": "false"}):
            self.assertIsNone(await github_app_service.repository_token("trusted-team", "acme/shop",
                                                                        github_app.READ_CODE))
            status = await github_app_service.status("trusted-team")
        self.assertEqual(status["enabled"], False)


if __name__ == "__main__":
    unittest.main()
