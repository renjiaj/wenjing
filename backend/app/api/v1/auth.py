"""认证接口：注册、登录、刷新、登出、当前用户。"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core import rate_limit
from app.core.config import settings
from app.core.errors import (
    AppException,
    ErrorCode,
    ForbiddenError,
    UnauthorizedError,
)
from app.core.response import success
from app.core.security import (
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.revoked_token import RevokedToken
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services import audit

router = APIRouter(prefix="/auth", tags=["认证"])

AUTH_RATE_LIMIT = 10  # /auth/* 每分钟 10 次


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _as_utc(value: datetime | None) -> datetime | None:
    """将可能为 naive 的数据库时间规范为 UTC aware。"""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _exp_to_datetime(exp: Any) -> datetime | None:
    """将 JWT exp（unix 秒）转换为 UTC datetime。"""
    if isinstance(exp, int | float):
        return datetime.fromtimestamp(exp, tz=UTC)
    return None


def _build_token_response(user: User, access: str, refresh: str) -> TokenResponse:
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/register")
async def register(
    request: Request,
    data: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """学生注册。角色固定为 student，管理员由系统引导创建。"""
    rate_limit.check_rate("auth", _client_key(request), limit=AUTH_RATE_LIMIT)
    exists = await db.scalar(select(User).where(User.username == data.username))
    if exists is not None:
        raise AppException("用户名已存在", ErrorCode.USERNAME_EXISTS, 409)

    user = User(
        id=str(uuid.uuid4()),
        username=data.username,
        password_hash=hash_password(data.password),
        role="student",
        display_name=data.display_name or data.username,
        email=data.email,
        is_active=True,
        must_change_password=False,
    )
    db.add(user)
    await db.flush()

    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="user.register",
        target=f"user:{user.id}",
        payload={"username": user.username, "role": user.role},
    )
    await db.commit()
    return success(UserOut.model_validate(user), "注册成功")


@router.post("/login")
async def login(
    request: Request,
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """登录：成功签发 access/refresh；失败累计次数，达阈值锁定。"""
    rate_limit.check_rate("auth", _client_key(request), limit=AUTH_RATE_LIMIT)
    user = await db.scalar(select(User).where(User.username == data.username))

    if user is None:
        await audit.append(
            db,
            actor="anonymous",
            action="auth.login_failed",
            target=f"user:{data.username}",
            payload={"reason": "not_found"},
        )
        await db.commit()
        raise UnauthorizedError("用户名或密码错误")

    locked_until = _as_utc(user.locked_until)
    if locked_until is not None and locked_until > _utcnow():
        await audit.append(
            db,
            actor=f"user:{user.id}",
            action="auth.login_locked",
            target=f"user:{user.id}",
        )
        await db.commit()
        remaining = int((locked_until - _utcnow()).total_seconds())
        minutes = max(1, (remaining + 59) // 60)
        raise AppException(
            f"账号已锁定，请 {minutes} 分钟后重试（剩余 {remaining} 秒）",
            ErrorCode.LOGIN_LOCKED,
            423,
        )

    if not user.is_active:
        raise ForbiddenError("账号已停用")

    if not verify_password(user.password_hash, data.password):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.LOGIN_MAX_FAILURES:
            user.locked_until = _utcnow() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            await audit.append(
                db,
                actor=f"user:{user.id}",
                action="auth.account_locked",
                target=f"user:{user.id}",
                payload={"max_failures": settings.LOGIN_MAX_FAILURES},
            )
        await audit.append(
            db,
            actor=f"user:{user.id}",
            action="auth.login_failed",
            target=f"user:{user.id}",
            payload={"failed_attempts": user.failed_login_attempts},
        )
        await db.commit()
        raise UnauthorizedError("用户名或密码错误")

    # 登录成功：重置失败计数与锁定
    user.failed_login_attempts = 0
    user.locked_until = None
    access = create_access_token(user.id, user.role)
    refresh = create_refresh_token(user.id)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="auth.login_success",
        target=f"user:{user.id}",
        payload={"role": user.role},
    )
    await db.commit()
    return success(_build_token_response(user, access, refresh), "登录成功")


@router.post("/refresh")
async def refresh(
    request: Request,
    data: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """刷新令牌：校验旧 refresh 有效后吊销其 jti 并签发新的一对令牌（旋转）。"""
    rate_limit.check_rate("auth", _client_key(request), limit=AUTH_RATE_LIMIT)
    try:
        payload = decode_token(data.refresh_token)
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("刷新令牌无效") from exc

    if payload.get("type") != REFRESH_TOKEN_TYPE:
        raise UnauthorizedError("令牌类型错误")

    jti = payload.get("jti")
    if not jti:
        raise UnauthorizedError("刷新令牌缺少标识")

    revoked = await db.scalar(select(RevokedToken).where(RevokedToken.jti == jti))
    if revoked is not None:
        raise UnauthorizedError("刷新令牌已失效")

    user_id = payload.get("sub")
    user = await db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise UnauthorizedError("用户不存在或已停用")

    db.add(
        RevokedToken(
            jti=jti,
            user_id=user_id,
            reason="refresh_rotate",
            expires_at=_exp_to_datetime(payload.get("exp")),
        )
    )
    access = create_access_token(user.id, user.role)
    refresh = create_refresh_token(user.id)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="auth.refresh",
        target=f"user:{user.id}",
    )
    await db.commit()
    return success(_build_token_response(user, access, refresh), "刷新成功")


@router.post("/logout")
async def logout(
    request: Request,
    data: LogoutRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """登出：吊销当前 refresh 的 jti（幂等）。"""
    rate_limit.check_rate("auth", _client_key(request), limit=AUTH_RATE_LIMIT)
    try:
        payload = decode_token(data.refresh_token)
    except jwt.PyJWTError:
        return success(None, "已登出")

    jti = payload.get("jti")
    user_id = payload.get("sub")
    if jti:
        existing = await db.scalar(select(RevokedToken).where(RevokedToken.jti == jti))
        if existing is None:
            db.add(
                RevokedToken(
                    jti=jti,
                    user_id=user_id,
                    reason="logout",
                    expires_at=_exp_to_datetime(payload.get("exp")),
                )
            )
    await audit.append(
        db,
        actor=f"user:{user_id}",
        action="auth.logout",
        target=f"user:{user_id}",
    )
    await db.commit()
    return success(None, "已登出")


@router.get("/me")
async def me(user: User = Depends(get_current_user)) -> dict:
    """获取当前登录用户信息。"""
    return success(UserOut.model_validate(user))
