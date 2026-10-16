"""OpenID Connect sign-in with Microsoft Entra ID and Google.

wren-ui drives the browser redirects; this module does the security-relevant
parts server side:

* ``build_authorization`` creates state / nonce / PKCE values and returns the
  provider authorization URL plus a short-lived signed *flow token* that
  carries them. wren-ui keeps the flow token in an HttpOnly cookie between
  the redirect out and the callback, so no server-side flow storage is needed.
* ``complete_authorization`` checks the callback against the flow token,
  exchanges the code, validates the id_token (signature via the provider's
  JWKS, issuer, audience, expiry, nonce) and applies the tenant / hosted
  domain restrictions, returning a verified identity.
"""

import base64
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from jose import JWTError, jwt

from app.config import get_settings

FLOW_TTL_SECONDS = 600
_METADATA_TTL_SECONDS = 3600
_MULTI_TENANT = {"common", "organizations", "consumers"}

DISPLAY_NAMES = {
    "local": "Email and password",
    "microsoft": "Microsoft",
    "google": "Google",
}


class SsoError(Exception):
    """Sign-in failed; the message is safe to show to the user."""


@dataclass
class ProviderConfig:
    name: str
    discovery_url: str
    client_id: str
    client_secret: str
    scopes: str = "openid email profile"
    extra_auth_params: dict[str, str] = field(default_factory=dict)
    # Accepted id_token issuers; None = the discovery document's issuer.
    issuers: list[str] | None = None


@dataclass
class SsoIdentity:
    provider: str
    subject: str
    email: str
    full_name: str | None


def _http_client() -> httpx.AsyncClient:
    # Indirection so tests can substitute a mock transport.
    return httpx.AsyncClient(timeout=10.0)


def provider_config(name: str) -> ProviderConfig | None:
    """Config for an enabled + fully configured SSO provider, else None."""
    s = get_settings()
    if name not in s.requested_providers:
        return None
    if name == "microsoft":
        tenant = s.microsoft_tenant_id.strip()
        if (
            not tenant
            or tenant.lower() in _MULTI_TENANT
            or not s.microsoft_client_id
            or not s.microsoft_client_secret
        ):
            return None
        return ProviderConfig(
            name="microsoft",
            discovery_url=(
                f"https://login.microsoftonline.com/{tenant}"
                "/v2.0/.well-known/openid-configuration"
            ),
            client_id=s.microsoft_client_id,
            client_secret=s.microsoft_client_secret,
            extra_auth_params={"response_mode": "query", "prompt": "select_account"},
        )
    if name == "google":
        if not s.google_client_id or not s.google_client_secret:
            return None
        hosted_domain = google_hosted_domain()
        params = {"prompt": "select_account"}
        if hosted_domain:
            params["hd"] = hosted_domain
        return ProviderConfig(
            name="google",
            discovery_url="https://accounts.google.com/.well-known/openid-configuration",
            client_id=s.google_client_id,
            client_secret=s.google_client_secret,
            extra_auth_params=params,
            issuers=["https://accounts.google.com", "accounts.google.com"],
        )
    return None


def google_hosted_domain() -> str:
    s = get_settings()
    if s.google_hosted_domain.strip():
        return s.google_hosted_domain.strip().lower()
    return s.allowed_domains[0] if s.allowed_domains else ""


def enabled_providers() -> list[str]:
    """Sign-in methods to offer, in configured order."""
    s = get_settings()
    result = []
    for name in s.requested_providers:
        if name == "local" or provider_config(name) is not None:
            if name not in result:
                result.append(name)
    return result


# ---------------------------------------------------------------- metadata
_metadata_cache: dict[str, tuple[float, dict]] = {}


async def _get_json(url: str, *, force: bool = False) -> dict:
    cached = _metadata_cache.get(url)
    if cached and not force and time.time() - cached[0] < _METADATA_TTL_SECONDS:
        return cached[1]
    async with _http_client() as client:
        resp = await client.get(url)
    if resp.status_code != 200:
        raise SsoError("Could not reach the sign-in provider")
    data = resp.json()
    _metadata_cache[url] = (time.time(), data)
    return data


async def _signing_key(jwks_uri: str, kid: str | None) -> dict:
    for force in (False, True):  # refetch once on key rotation
        keys = (await _get_json(jwks_uri, force=force)).get("keys", [])
        for key in keys:
            if kid is None or key.get("kid") == kid:
                return key
    raise SsoError("Sign-in token was signed with an unknown key")


# ------------------------------------------------------------------- flow
def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


async def build_authorization(provider: str, redirect_uri: str) -> tuple[str, str]:
    cfg = provider_config(provider)
    if cfg is None:
        raise SsoError(f"Sign-in with {provider} is not enabled")
    metadata = await _get_json(cfg.discovery_url)

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())

    params = {
        "response_type": "code",
        "client_id": cfg.client_id,
        "redirect_uri": redirect_uri,
        "scope": cfg.scopes,
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        **cfg.extra_auth_params,
    }
    url = f"{metadata['authorization_endpoint']}?{urlencode(params)}"

    s = get_settings()
    flow_token = jwt.encode(
        {
            "typ": "sso_flow",
            "provider": provider,
            "state": state,
            "nonce": nonce,
            "verifier": verifier,
            "redirect_uri": redirect_uri,
            "exp": datetime.now(timezone.utc) + timedelta(seconds=FLOW_TTL_SECONDS),
        },
        s.jwt_secret,
        algorithm=s.jwt_algorithm,
    )
    return url, flow_token


def _read_flow(flow_token: str) -> dict:
    s = get_settings()
    try:
        flow = jwt.decode(flow_token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except JWTError as exc:
        raise SsoError("Sign-in session expired — please try again") from exc
    if flow.get("typ") != "sso_flow":
        raise SsoError("Invalid sign-in session")
    return flow


async def complete_authorization(
    flow_token: str, code: str, state: str, redirect_uri: str
) -> SsoIdentity:
    flow = _read_flow(flow_token)
    if not hmac.compare_digest(str(flow.get("state", "")), state or ""):
        raise SsoError("Sign-in state mismatch — please try again")
    if flow.get("redirect_uri") != redirect_uri:
        raise SsoError("Sign-in redirect mismatch")
    cfg = provider_config(flow["provider"])
    if cfg is None:
        raise SsoError("This sign-in method is no longer enabled")
    metadata = await _get_json(cfg.discovery_url)

    async with _http_client() as client:
        resp = await client.post(
            metadata["token_endpoint"],
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": cfg.client_id,
                "client_secret": cfg.client_secret,
                "code_verifier": flow["verifier"],
            },
            headers={"Accept": "application/json"},
        )
    if resp.status_code != 200:
        detail = ""
        try:
            detail = resp.json().get("error_description") or resp.json().get("error", "")
        except ValueError:
            pass
        raise SsoError(f"The sign-in provider rejected the request. {detail}".strip())
    tokens = resp.json()
    id_token = tokens.get("id_token")
    if not id_token:
        raise SsoError("The sign-in provider returned no identity token")

    claims = await verify_id_token(
        cfg, metadata, id_token, flow["nonce"], tokens.get("access_token")
    )
    return identity_from_claims(cfg.name, claims)


async def verify_id_token(
    cfg: ProviderConfig,
    metadata: dict,
    id_token: str,
    nonce: str,
    access_token: str | None,
) -> dict:
    try:
        header = jwt.get_unverified_header(id_token)
    except JWTError as exc:
        raise SsoError("Malformed identity token") from exc
    if header.get("alg") != "RS256":
        raise SsoError("Unsupported identity token algorithm")
    key = await _signing_key(metadata["jwks_uri"], header.get("kid"))
    try:
        claims = jwt.decode(
            id_token,
            key,
            algorithms=["RS256"],
            audience=cfg.client_id,
            issuer=cfg.issuers or metadata["issuer"],
            access_token=access_token,
        )
    except JWTError as exc:
        raise SsoError(f"Identity token rejected: {exc}") from exc
    if not hmac.compare_digest(str(claims.get("nonce", "")), nonce):
        raise SsoError("Identity token nonce mismatch")
    return claims


def identity_from_claims(provider: str, claims: dict) -> SsoIdentity:
    subject = claims.get("sub")
    if not subject:
        raise SsoError("Identity token has no subject")
    if provider == "microsoft":
        # Single-tenant app + issuer check pin the tenant; the UPN /
        # preferred_username is administered by that tenant.
        email = claims.get("email") or claims.get("preferred_username") or ""
        # Entra `sub` is per-app pairwise; `oid` is the stable user id.
        subject = claims.get("oid") or subject
    elif provider == "google":
        email = claims.get("email") or ""
        if claims.get("email_verified") is not True:
            raise SsoError("Your Google email address is not verified")
        hosted_domain = google_hosted_domain()
        if hosted_domain and (claims.get("hd") or "").lower() != hosted_domain:
            raise SsoError(
                f"Sign in with your {hosted_domain} Google Workspace account"
            )
    else:
        raise SsoError("Unknown sign-in provider")
    if "@" not in email:
        raise SsoError("The sign-in provider did not return an email address")
    return SsoIdentity(
        provider=provider,
        subject=str(subject),
        email=email.strip().lower(),
        full_name=claims.get("name"),
    )
