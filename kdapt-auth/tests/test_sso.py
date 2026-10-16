"""SSO flow tests against a mocked OIDC provider (no network).

Run: pip install pytest && pytest -q   (from kdapt-auth/)
"""

import asyncio
import base64
import hashlib
import os
import time
from urllib.parse import parse_qs, urlparse

os.environ.update(
    {
        "JWT_SECRET": "test-secret",
        "ALLOWED_EMAIL_DOMAINS": "karyatech.com",
        "AUTH_PROVIDERS": "local,microsoft,google",
        "MICROSOFT_TENANT_ID": "tenant-guid",
        "MICROSOFT_CLIENT_ID": "ms-client",
        "MICROSOFT_CLIENT_SECRET": "ms-secret",
        "GOOGLE_CLIENT_ID": "g-client",
        "GOOGLE_CLIENT_SECRET": "g-secret",
    }
)

import httpx  # noqa: E402
import pytest  # noqa: E402
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from jose import jwk, jwt  # noqa: E402

from app import sso  # noqa: E402
from app.config import get_settings  # noqa: E402

REDIRECT = "https://kdapt.example.com/api/auth/sso/callback"
MS_ISSUER = "https://login.microsoftonline.com/tenant-guid/v2.0"
MS_DISCOVERY = (
    "https://login.microsoftonline.com/tenant-guid/v2.0/.well-known/openid-configuration"
)
GOOGLE_DISCOVERY = "https://accounts.google.com/.well-known/openid-configuration"


def _keypair():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    return private_pem, public_pem


SIGNING_KEY, PUBLIC_KEY = _keypair()
OTHER_KEY, _ = _keypair()
JWK = {**jwk.construct(PUBLIC_KEY, "RS256").to_dict(), "kid": "k1", "use": "sig"}


class FakeProvider:
    """Serves discovery, JWKS and the token endpoint; mints id_tokens."""

    def __init__(self, provider: str):
        self.provider = provider
        self.claims_override: dict = {}
        self.sign_with = SIGNING_KEY
        self.expected_challenge: str | None = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        base = "https://login.microsoftonline.com/tenant-guid"
        if self.provider == "google":
            base = "https://oauth2.example.google"
        if url in (MS_DISCOVERY, GOOGLE_DISCOVERY):
            return httpx.Response(
                200,
                json={
                    "issuer": MS_ISSUER
                    if self.provider == "microsoft"
                    else "https://accounts.google.com",
                    "authorization_endpoint": f"{base}/authorize",
                    "token_endpoint": f"{base}/token",
                    "jwks_uri": f"{base}/keys",
                },
            )
        if url == f"{base}/keys":
            return httpx.Response(200, json={"keys": [JWK]})
        if url == f"{base}/token":
            form = parse_qs(request.content.decode())
            verifier = form["code_verifier"][0]
            challenge = (
                base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
                .rstrip(b"=")
                .decode()
            )
            assert challenge == self.expected_challenge, "PKCE verifier mismatch"
            return httpx.Response(200, json={"id_token": self.id_token(form)})
        return httpx.Response(404)

    def id_token(self, form) -> str:
        now = int(time.time())
        if self.provider == "microsoft":
            claims = {
                "iss": MS_ISSUER,
                "aud": "ms-client",
                "sub": "pairwise-sub",
                "oid": "object-id-1",
                "preferred_username": "BalaB@karyatech.com",
                "name": "Bala B",
                "tid": "tenant-guid",
            }
        else:
            claims = {
                "iss": "https://accounts.google.com",
                "aud": "g-client",
                "sub": "google-sub-1",
                "email": "balab@karyatech.com",
                "email_verified": True,
                "hd": "karyatech.com",
                "name": "Bala B",
            }
        claims.update({"iat": now, "exp": now + 300, "nonce": self.nonce})
        claims.update(self.claims_override)
        return jwt.encode(claims, self.sign_with, algorithm="RS256", headers={"kid": "k1"})


@pytest.fixture
def fake(monkeypatch, request):
    get_settings.cache_clear()
    sso._metadata_cache.clear()
    provider = FakeProvider(getattr(request, "param", "microsoft"))
    monkeypatch.setattr(
        sso,
        "_http_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(provider.handler)),
    )
    return provider


def _start(fake: FakeProvider):
    url, flow = asyncio.run(sso.build_authorization(fake.provider, REDIRECT))
    params = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    fake.nonce = params["nonce"]
    fake.expected_challenge = params["code_challenge"]
    return params, flow


def _finish(flow, state, redirect=REDIRECT):
    return asyncio.run(sso.complete_authorization(flow, "the-code", state, redirect))


def test_enabled_providers_in_configured_order(fake):
    assert sso.enabled_providers() == ["local", "microsoft", "google"]


def test_multi_tenant_microsoft_is_not_offered(fake, monkeypatch):
    monkeypatch.setenv("MICROSOFT_TENANT_ID", "common")
    get_settings.cache_clear()
    assert "microsoft" not in sso.enabled_providers()


def test_microsoft_happy_path(fake):
    params, flow = _start(fake)
    assert params["code_challenge_method"] == "S256"
    assert params["redirect_uri"] == REDIRECT
    identity = _finish(flow, params["state"])
    assert identity.email == "balab@karyatech.com"
    assert identity.subject == "object-id-1"  # stable oid, not pairwise sub
    assert identity.full_name == "Bala B"


@pytest.mark.parametrize("fake", ["google"], indirect=True)
def test_google_happy_path_sends_hosted_domain(fake):
    params, flow = _start(fake)
    assert params["hd"] == "karyatech.com"
    identity = _finish(flow, params["state"])
    assert identity.subject == "google-sub-1"


def test_state_mismatch_rejected(fake):
    _, flow = _start(fake)
    with pytest.raises(sso.SsoError, match="state"):
        _finish(flow, "forged-state")


def test_redirect_mismatch_rejected(fake):
    params, flow = _start(fake)
    with pytest.raises(sso.SsoError, match="redirect"):
        _finish(flow, params["state"], "https://evil.example/cb")


def test_tampered_flow_token_rejected(fake):
    params, flow = _start(fake)
    with pytest.raises(sso.SsoError):
        _finish(flow[:-4] + "AAAA", params["state"])


@pytest.mark.parametrize(
    "override, match",
    [
        ({"nonce": "replayed"}, "nonce"),
        ({"aud": "someone-else"}, "rejected"),
        ({"iss": "https://login.microsoftonline.com/other-tenant/v2.0"}, "rejected"),
        ({"exp": int(time.time()) - 10}, "rejected"),
    ],
)
def test_bad_id_token_claims_rejected(fake, override, match):
    params, flow = _start(fake)
    fake.claims_override = override
    with pytest.raises(sso.SsoError, match=match):
        _finish(flow, params["state"])


def test_id_token_signed_by_unknown_key_rejected(fake):
    params, flow = _start(fake)
    fake.sign_with = OTHER_KEY
    with pytest.raises(sso.SsoError):
        _finish(flow, params["state"])


@pytest.mark.parametrize("fake", ["google"], indirect=True)
def test_google_other_workspace_rejected(fake):
    params, flow = _start(fake)
    fake.claims_override = {"hd": "gmail-workspace.com"}
    with pytest.raises(sso.SsoError, match="karyatech.com"):
        _finish(flow, params["state"])


@pytest.mark.parametrize("fake", ["google"], indirect=True)
def test_google_unverified_email_rejected(fake):
    params, flow = _start(fake)
    fake.claims_override = {"email_verified": False}
    with pytest.raises(sso.SsoError, match="verified"):
        _finish(flow, params["state"])
