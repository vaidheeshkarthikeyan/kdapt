from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(
        default="postgresql+asyncpg://wrenai:kdapt@postgres-kdapt:5432/kdapt",
        alias="KDAPT_AUTH_DATABASE_URL",
    )
    jwt_secret: str = Field(default="change-me-in-production", alias="JWT_SECRET")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_expiry_minutes: int = Field(default=60, alias="JWT_EXPIRY_MINUTES")

    bcrypt_rounds: int = Field(default=12, alias="BCRYPT_ROUNDS")

    cors_origins: str = Field(default="*", alias="KDAPT_AUTH_CORS_ORIGINS")

    bootstrap_admin_email: str | None = Field(
        default=None, alias="KDAPT_AUTH_BOOTSTRAP_ADMIN_EMAIL"
    )
    bootstrap_admin_password: str | None = Field(
        default=None, alias="KDAPT_AUTH_BOOTSTRAP_ADMIN_PASSWORD"
    )

    # Comma-separated email domains allowed to hold accounts (e.g.
    # "karyatech.com"). Empty = any domain. Enforced on signup, admin
    # create-user, login and bootstrap.
    allowed_email_domains: str = Field(default="", alias="ALLOWED_EMAIL_DOMAINS")
    # When false, /auth/signup only works for the very first user (so a
    # fresh install without a bootstrap admin can still be claimed); every
    # later account must be created by an admin.
    allow_self_signup: bool = Field(default=True, alias="ALLOW_SELF_SIGNUP")

    @property
    def allowed_domains(self) -> list[str]:
        return [
            d.strip().lower().lstrip("@")
            for d in self.allowed_email_domains.split(",")
            if d.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
