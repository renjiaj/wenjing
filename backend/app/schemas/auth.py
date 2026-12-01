"""认证相关 Pydantic 模型（含长度与字符集校验）。"""

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validation import validate_email, validate_free_text, validate_username


class RegisterRequest(BaseModel):
    """注册请求。注册用户角色固定为学生。"""

    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)
    display_name: str | None = Field(default=None, max_length=128)
    email: str | None = Field(default=None, max_length=255)

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: str) -> str:
        return validate_username(value)

    @field_validator("display_name")
    @classmethod
    def _check_display_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return validate_free_text(value, field="显示名", max_len=128, allow_newlines=False)

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str | None) -> str | None:
        return validate_email(value)

    @field_validator("password")
    @classmethod
    def _check_password_strength(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("密码至少 8 位")
        if re.search(r"[A-Za-z]", value) is None or re.search(r"\d", value) is None:
            raise ValueError("密码需同时包含字母与数字")
        return value


class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    role: str
    display_name: str | None = None
    email: str | None = None
    is_active: bool
    must_change_password: bool


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
