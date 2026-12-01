"""审计日志模型（audit_logs 表）。

采用哈希链：curr_hash = SHA256(prev_hash + actor + action + target + payload_sha256 + timestamp)。
仅存储载荷摘要（payload_sha256），不存储正文/答案/提示/回复等敏感内容。
"""

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditLog(Base):
    """审计日志条目。"""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    curr_hash: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    # 使用 UTC ISO8601 字符串，保证哈希计算与存储一致
    timestamp: Mapped[str] = mapped_column(String(40), nullable=False)
