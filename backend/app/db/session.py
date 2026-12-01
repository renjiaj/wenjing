"""异步数据库引擎、会话工厂与 FastAPI 依赖。

DATABASE_URL 来自环境变量；开发默认 SQLite(aiosqlite)。
内存 SQLite 使用 StaticPool 保证同一进程内共享单连接（便于测试隔离）。
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.config import settings

_url = settings.DATABASE_URL
_engine_kwargs: dict = {"echo": settings.DB_ECHO}
if _url.startswith("sqlite") and ":memory:" in _url:
    _engine_kwargs["poolclass"] = StaticPool
    _engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_async_engine(_url, **_engine_kwargs)

async_session_factory = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖：每个请求一个 AsyncSession。"""
    async with async_session_factory() as session:
        yield session
