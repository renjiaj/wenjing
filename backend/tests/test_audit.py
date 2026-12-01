"""审计链测试：有效链校验与篡改检出。"""

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.audit_log import AuditLog
from app.services import audit


async def _make_engine():
    """创建测试专用内存数据库引擎（独立于全局引擎，避免事件循环冲突）。"""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine


async def test_audit_chain_valid_then_tamper_detected() -> None:
    """正常链应校验通过；篡改任一条目后应检出断链位置。"""
    engine = await _make_engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await audit.append(
                session, actor="system", action="test.one", target="t1", payload={"a": 1}
            )
            await audit.append(
                session, actor="system", action="test.two", target="t2", payload={"b": 2}
            )
            await session.commit()

            result = await audit.verify_chain(session)
            assert result["valid"] is True
            assert result["count"] == 2

            first_id = (
                await session.execute(select(AuditLog.id).order_by(AuditLog.id))
            ).scalars().first()

            # 篡改第一条的 target，破坏哈希链
            await session.execute(
                update(AuditLog)
                .where(AuditLog.id == first_id)
                .values(target="tampered")
            )
            await session.commit()

            broken = await audit.verify_chain(session)
            assert broken["valid"] is False
            assert broken["broken_at"] == first_id
    finally:
        await engine.dispose()


async def test_audit_payload_not_stored_in_plaintext() -> None:
    """审计仅存载荷摘要，不存明文载荷。"""
    engine = await _make_engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            secret = "这是不应出现在审计明文中的正文"
            await audit.append(
                session,
                actor="system",
                action="test.secret",
                target="t3",
                payload={"note": secret},
            )
            await session.commit()
            row = (
                await session.execute(select(AuditLog).order_by(AuditLog.id.desc()))
            ).scalars().first()
            assert row is not None
            assert secret not in row.actor
            assert secret not in row.target
            assert len(row.payload_sha256) == 64
    finally:
        await engine.dispose()
