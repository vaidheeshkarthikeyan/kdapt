from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_session
from app.dependencies import get_current_user
from app.email_policy import normalize_email, require_allowed_email
from app.models import Session, User
from app.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    TokenResponse,
    UserCreate,
    UserOut,
    VerifyRequest,
    VerifyResponse,
)
from app.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _require_local_login() -> None:
    if not get_settings().local_login_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password sign-in is disabled — use single sign-on",
        )


async def issue_session(db: AsyncSession, user: User) -> TokenResponse:
    """Create a JWT + revocable session row for an authenticated user."""
    token, jti, expires_at = create_access_token(user.id, user.email, user.is_admin)
    db.add(Session(user_id=user.id, jwt_id=jti, expires_at=expires_at))
    await db.commit()
    return TokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserOut.model_validate(user),
    )


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def signup(payload: UserCreate, db: AsyncSession = Depends(get_session)):
    _require_local_login()
    email = normalize_email(payload.email)
    require_allowed_email(email)

    user_count = await db.scalar(select(func.count()).select_from(User))
    is_first_user = (user_count or 0) == 0

    if not is_first_user and not get_settings().allow_self_signup:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self sign-up is disabled — ask an administrator for an account",
        )

    if not is_first_user and payload.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts can only be created by an existing admin",
        )

    existing = await db.scalar(select(User).where(func.lower(User.email) == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already registered"
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        # First user is auto-admin so the system has at least one admin.
        is_admin=is_first_user or payload.is_admin,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_session)):
    _require_local_login()
    email = normalize_email(payload.email)
    require_allowed_email(email)
    user = await db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )
    if user.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled"
        )

    return await issue_session(db, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_session)
):
    # Revoke all of this user's currently-live sessions. For per-token
    # revocation pass the JTI back from the client and revoke just that row.
    sessions = await db.scalars(
        select(Session).where(Session.user_id == user.id, Session.revoked_at.is_(None))
    )
    now = datetime.now(timezone.utc)
    for session_row in sessions:
        session_row.revoked_at = now
    await db.commit()
    return None


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    _require_local_login()
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    user.password_hash = hash_password(payload.new_password)
    await db.commit()
    return None


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user


@router.post("/verify", response_model=VerifyResponse)
async def verify(payload: VerifyRequest, db: AsyncSession = Depends(get_session)):
    # Used by wren-ui (server-side) to check tokens it received from
    # browsers. Returns 200 with valid=false on failure rather than 401, so
    # the caller can distinguish "token invalid" from "auth service down".
    try:
        claims = decode_token(payload.token)
    except ValueError as exc:
        return VerifyResponse(valid=False, reason=str(exc))

    jwt_id = claims.get("jti")
    user_id = claims.get("sub")
    if not jwt_id or not user_id:
        return VerifyResponse(valid=False, reason="Malformed token")

    session_row = await db.scalar(select(Session).where(Session.jwt_id == jwt_id))
    if session_row is None:
        return VerifyResponse(valid=False, reason="Unknown session")
    if session_row.revoked_at is not None:
        return VerifyResponse(valid=False, reason="Revoked")

    import uuid as _uuid

    user = await db.scalar(select(User).where(User.id == _uuid.UUID(user_id)))
    if user is None or user.status != "ACTIVE":
        return VerifyResponse(valid=False, reason="User inactive")

    return VerifyResponse(valid=True, user=UserOut.model_validate(user))
