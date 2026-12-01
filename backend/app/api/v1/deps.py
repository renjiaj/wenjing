"""认证依赖注入：解析当前用户与角色校验。"""

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import ACCESS_TOKEN_TYPE, decode_token
from app.db.session import get_db
from app.models.user import User

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    """从 Bearer access 令牌解析当前用户。"""
    if credentials is None:
        raise UnauthorizedError("缺少认证信息")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("令牌已过期") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("令牌无效") from exc

    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise UnauthorizedError("令牌类型错误")

    user_id = payload.get("sub")
    user = await db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise UnauthorizedError("用户不存在或已停用")
    return user


def require_roles(*roles: str):
    """构造角色校验依赖：仅允许指定角色访问。"""

    async def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ForbiddenError("无权限访问该资源")
        return user

    return _checker
