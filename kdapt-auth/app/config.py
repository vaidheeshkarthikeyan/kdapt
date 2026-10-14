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


@lru_cache
def get_settings() -> Settings:
    return Settings()
