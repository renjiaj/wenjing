"""启动引导：users 为空时创建初始管理员。"""

import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.models.user import User

logger = logging.getLogger("wenjing.bootstrap")


async def bootstrap_admin(session: AsyncSession) -> None:
    """若用户表为空，则按 ADMIN_USERNAME/ADMIN_PASSWORD 创建管理员。

    日志仅记录用户名，绝不打印密码。
    """
    count = (
        await session.execute(select(func.count()).select_from(User))
    ).scalar_one()
    if count and count > 0:
        return

    admin = User(
        id=str(uuid.uuid4()),
        username=settings.ADMIN_USERNAME,
        password_hash=hash_password(settings.ADMIN_PASSWORD),
        role="admin",
        display_name="系统管理员",
        is_active=True,
        must_change_password=True,
    )
    session.add(admin)
    await session.commit()
    logger.info(
        "已创建初始管理员账号：%s（首次登录须修改密码）", settings.ADMIN_USERNAME
    )
