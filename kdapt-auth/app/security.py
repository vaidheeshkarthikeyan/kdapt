import uuid
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import get_settings

_settings = get_settings()
_pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=_settings.bcrypt_rounds,
)


def hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _pwd_context.verify(password, hashed)


def create_access_token(
    user_id: uuid.UUID,
    email: str,
    is_admin: bool,
) -> tuple[str, str, datetime]:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=_settings.jwt_expiry_minutes
    )
    jti = uuid.uuid4().hex
    payload = {
        "sub": str(user_id),
        "email": email,
        "is_admin": is_admin,
        "jti": jti,
        "exp": expires_at,
        "iss": "kdapt-auth",
    }
    token = jwt.encode(payload, _settings.jwt_secret, algorithm=_settings.jwt_algorithm)
    return token, jti, expires_at


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            _settings.jwt_secret,
            algorithms=[_settings.jwt_algorithm],
            options={"require": ["exp", "sub", "jti"]},
        )
    except JWTError as exc:
        raise ValueError(str(exc)) from exc
