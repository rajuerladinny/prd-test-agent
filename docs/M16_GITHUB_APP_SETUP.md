# M16a — GitHub App setup foundation

This increment prepares GitHub App registration settings for a single trusted
team. It does not implement GitHub sign-in, registration, callback handling,
installation ownership, token issuance, repository authorization or tenancy.

## Operator configuration

| Setting | Purpose |
|---|---|
| `ENABLE_GITHUB_APP_SETUP=true` | Enable the owner-only planning endpoint; disabled by default |
| `GITHUB_APP_HOMEPAGE` | Explicit HTTPS DNS origin, for example `https://agent.example.com` |
| Existing orchestration owner authentication | Required before setup data is returned |

`GET /api/orchestration/github-app/setup` returns the read profile.
Add `?profile=writeback` to preview the separate writeback permission profile.
The existing orchestration feature flag and owner credential are required.
The endpoint returns no secret values and performs no outbound requests or writes.

The returned `manifest` is a configuration template. It has no registration or
OAuth callback and is not submitted to GitHub by this product. An operator can
review its permission settings while preparing an App registration. Do not start
a manifest conversion flow until callback state validation and server-side secret
storage are implemented.

| Profile | Contents | Actions | Pull requests | Metadata |
|---|---|---|---|---|
| read (default) | Read | Read | None | Read |
| writeback | Write | Read | Write | Read |

Both profiles describe a private GitHub App with no subscribed events and no
OAuth request during installation. Select only the repositories required by the
pilot when installation support becomes available. The writeback profile's
permissions do not remove the existing human approval gates.

No installation tokens or private keys are accepted, stored or exposed in this
increment. Existing server tokens and single-team sign-in remain in use.

## Validation and remaining work

Added tests cover default read permissions, explicit writeback permissions,
owner authorization, disabled flags, invalid profiles, homepage validation and
secret non-disclosure. Run:

```sh
python -m unittest backend.test_github_app_setup
python -m unittest discover -s backend -t .
```

Tests were not executed during preparation because the execution environment was
unavailable. GitHub Actions quota is exhausted. This increment remains a draft
until Python tests and the pending M15 build/browser checks can run.

Subsequent increments must implement state-bound registration/OAuth callbacks,
server-side secret storage, authenticated installation-to-owner binding,
short-lived tokens restricted to selected repositories, revoked-installation
handling and per-user authorization. A successful installation callback alone
must never establish repository ownership.

## Reference

[GitHub App manifest documentation](https://docs.github.com/en/apps/sharing-github-apps/registering-a-github-app-from-a-manifest)
