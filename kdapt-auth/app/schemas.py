import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserBase(BaseModel):
    email: EmailStr
    full_name: str | None = None


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)
    is_admin: bool = False


class UserUpdate(BaseModel):
    full_name: str | None = None
    is_admin: bool | None = None
    status: str | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserOut(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    is_admin: bool
    status: str
    created_at: datetime
    updated_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut


class VerifyRequest(BaseModel):
    token: str


class VerifyResponse(BaseModel):
    valid: bool
    user: UserOut | None = None
    reason: str | None = None


class AuthProvider(BaseModel):
    id: str
    name: str


class AuthProvidersResponse(BaseModel):
    providers: list[AuthProvider]


class SsoAuthorizeRequest(BaseModel):
    redirect_uri: str


class SsoAuthorizeResponse(BaseModel):
    authorization_url: str
    flow_token: str


class SsoCallbackRequest(BaseModel):
    flow_token: str
    code: str
    state: str
    redirect_uri: str
