"""审计服务：哈希链式审计日志。

哈希链公式：
    curr_hash = SHA256(prev_hash + actor + action + target + payload_sha256 + timestamp)
其中 payload_sha256 为载荷规范化 JSON 的 SHA256 摘要，仅存摘要不存正文，
保证日志与数据库中都不出现正文/答案/提示/回复/密钥。

调用方在业务事务内 append() 后统一 commit，保证"业务变更 + 审计"原子落库。
"""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog

GENESIS_HASH = "0" * 64


def _sha256_hex(text: str) -> str:
    """计算字符串的 SHA256 十六进制摘要。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _payload_hash(payload: Any) -> str:
    """计算载荷摘要：字典/列表用规范化 JSON，其余转字符串。"""
    if payload is None:
        canonical = ""
    elif isinstance(payload, dict | list):
        canonical = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
        )
    else:
        canonical = str(payload)
    return _sha256_hex(canonical)


def _compute_hash(
    prev_hash: str,
    actor: str,
    action: str,
    target: str,
    payload_sha256: str,
    timestamp: str,
) -> str:
    """按约定公式计算当前条目哈希。"""
    return _sha256_hex(
        f"{prev_hash}{actor}{action}{target}{payload_sha256}{timestamp}"
    )


async def append(
    session: AsyncSession,
    *,
    actor: str,
    action: str,
    target: str,
    payload: Any = None,
    timestamp: str | None = None,
) -> AuditLog:
    """追加一条审计记录（不 commit，由调用方统一提交）。"""
    ts = timestamp or datetime.now(UTC).isoformat()
    payload_sha = _payload_hash(payload)

    last = (
        await session.execute(
            select(AuditLog).order_by(AuditLog.id.desc()).limit(1)
        )
    ).scalar_one_or_none()
    prev_hash = last.curr_hash if last is not None else GENESIS_HASH
    curr_hash = _compute_hash(prev_hash, actor, action, target, payload_sha, ts)

    record = AuditLog(
        actor=actor,
        action=action,
        target=target,
        payload_sha256=payload_sha,
        prev_hash=prev_hash,
        curr_hash=curr_hash,
        timestamp=ts,
    )
    session.add(record)
    await session.flush()
    return record


async def verify_chain(session: AsyncSession) -> dict[str, Any]:
    """校验整条审计链，返回是否有效、条目数与首个断链位置。"""
    rows = (
        await session.execute(select(AuditLog).order_by(AuditLog.id.asc()))
    ).scalars().all()

    prev_hash = GENESIS_HASH
    for row in rows:
        expected = _compute_hash(
            prev_hash,
            row.actor,
            row.action,
            row.target,
            row.payload_sha256,
            row.timestamp,
        )
        if row.prev_hash != prev_hash or row.curr_hash != expected:
            return {"valid": False, "count": len(rows), "broken_at": row.id}
        prev_hash = row.curr_hash

    return {"valid": True, "count": len(rows), "broken_at": None}
