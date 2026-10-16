import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.email_policy import is_email_allowed, normalize_email
from app.models import User
from app.routers import auth, sso, users
from app.security import hash_password
from app import sso as sso_flow

logger = logging.getLogger("kdapt-auth")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Kdapt-Auth", version="0.1.0")
_settings = get_settings()


# Surface the real cause of any unhandled exception in the container logs and
# in the response body. Without this, FastAPI returns "Internal Server Error"
# with no detail and the stack trace only shows up if you scroll the logs.
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    tb = traceback.format_exc()
    logger.error(
        "Unhandled exception on %s %s\n%s",
        request.method,
        request.url.path,
        tb,
    )
    return JSONResponse(
        status_code=500,
        content={
            "detail": f"{type(exc).__name__}: {exc}",
        },
    )

origins = (
    [o.strip() for o in _settings.cors_origins.split(",") if o.strip()]
    if _settings.cors_origins != "*"
    else ["*"]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(sso.router)
app.include_router(users.router)


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.on_event("startup")
async def on_startup():
    await init_db()

    logger.info(
        "Email domains allowed: %s; self sign-up: %s",
        ", ".join(_settings.allowed_domains) or "any",
        "enabled" if _settings.allow_self_signup else "disabled",
    )
    enabled = sso_flow.enabled_providers()
    logger.info("Sign-in methods: %s", ", ".join(enabled) or "none")
    for name in _settings.requested_providers:
        if name not in enabled:
            logger.warning(
                "AUTH_PROVIDERS lists %r but it is not configured "
                "(client id/secret/tenant missing) — not offered",
                name,
            )

    if _settings.bootstrap_admin_email and _settings.bootstrap_admin_password:
        email = normalize_email(_settings.bootstrap_admin_email)
        if not is_email_allowed(email):
            logger.error(
                "Bootstrap admin %s is outside ALLOWED_EMAIL_DOMAINS — skipped",
                email,
            )
            return
        async with SessionLocal() as db:
            existing = await db.scalar(
                select(User).where(func.lower(User.email) == email)
            )
            # Create-only: changing the password in .env later does not
            # reset an existing account (use change-password instead).
            if existing is None:
                logger.info("Bootstrapping admin user %s", email)
                db.add(
                    User(
                        email=email,
                        password_hash=hash_password(_settings.bootstrap_admin_password),
                        full_name="Bootstrap Admin",
                        is_admin=True,
                    )
                )
                await db.commit()
