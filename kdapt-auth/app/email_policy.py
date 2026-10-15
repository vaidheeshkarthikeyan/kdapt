from fastapi import HTTPException, status

from app.config import get_settings


def normalize_email(email: str) -> str:
    return email.strip().lower()


def is_email_allowed(email: str) -> bool:
    domains = get_settings().allowed_domains
    if not domains:
        return True
    return normalize_email(email).rsplit("@", 1)[-1] in domains


def require_allowed_email(email: str) -> None:
    if not is_email_allowed(email):
        domains = ", ".join(get_settings().allowed_domains)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Only {domains} email addresses are allowed",
        )
