import logging
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import sso
from app.config import get_settings
from app.database import get_session
from app.email_policy import is_email_allowed
from app.models import Identity, User
from app.routers.auth import issue_session
from app.schemas import (
    AuthProvider,
    AuthProvidersResponse,
    SsoAuthorizeRequest,
    SsoAuthorizeResponse,
    SsoCallbackRequest,
    TokenResponse,
)
from app.security import hash_password

logger = logging.getLogger("kdapt-auth.sso")

router = APIRouter(prefix="/api/v1/auth", tags=["sso"])


@router.get("/providers", response_model=AuthProvidersResponse)
async def providers():
    return AuthProvidersResponse(
        providers=[
            AuthProvider(id=name, name=sso.DISPLAY_NAMES.get(name, name))
            for name in sso.enabled_providers()
        ]
    )


@router.post("/sso/{provider}/authorize", response_model=SsoAuthorizeResponse)
async def authorize(provider: str, payload: SsoAuthorizeRequest):
    try:
        url, flow_token = await sso.build_authorization(provider, payload.redirect_uri)
    except sso.SsoError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return SsoAuthorizeResponse(authorization_url=url, flow_token=flow_token)


@router.post("/sso/callback", response_model=TokenResponse)
async def callback(payload: SsoCallbackRequest, db: AsyncSession = Depends(get_session)):
    try:
        identity = await sso.complete_authorization(
            payload.flow_token, payload.code, payload.state, payload.redirect_uri
        )
    except sso.SsoError as exc:
        logger.warning("SSO callback rejected: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    if not is_email_allowed(identity.email):
        domains = ", ".join(get_settings().allowed_domains)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Only {domains} accounts can sign in",
        )

    user = await _find_or_create_user(db, identity)
    if user.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled"
        )
    logger.info("SSO sign-in: %s via %s", user.email, identity.provider)
    return await issue_session(db, user)


async def _find_or_create_user(db: AsyncSession, identity: sso.SsoIdentity) -> User:
    now = datetime.now(timezone.utc)
    link = await db.scalar(
        select(Identity).where(
            Identity.provider == identity.provider,
            Identity.subject == identity.subject,
        )
    )
    if link is not None:
        user = await db.get(User, link.user_id)
        link.last_login_at = now
        link.email = identity.email
        return user

    # First SSO sign-in for this identity: link to an existing account with
    # the same email (e.g. the bootstrap admin), or provision a new one.
    user = await db.scalar(
        select(User).where(func.lower(User.email) == identity.email)
    )
    if user is None:
        if not get_settings().sso_auto_provision:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No account exists for this email — ask an administrator",
            )
        user = User(
            email=identity.email,
            # SSO-only account: an unguessable password nobody knows.
            password_hash=hash_password(secrets.token_urlsafe(32)),
            full_name=identity.full_name,
            is_admin=False,
        )
        db.add(user)
        await db.flush()
        logger.info("Provisioned %s from %s sign-in", user.email, identity.provider)
    elif not user.full_name and identity.full_name:
        user.full_name = identity.full_name

    db.add(
        Identity(
            user_id=user.id,
            provider=identity.provider,
            subject=identity.subject,
            email=identity.email,
            last_login_at=now,
        )
    )
    return user
