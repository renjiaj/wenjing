"""治理类模型：路由策略、证据包、申诉。"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class RoutingPolicy(Base):
    __tablename__ = "routing_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scope: Mapped[str] = mapped_column(String(16), nullable=False, default="GLOBAL")
    scope_id: Mapped[str | None] = mapped_column(String(36))
    high_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=60.0)
    manual_low: Mapped[float] = mapped_column(Float, nullable=False, default=40.0)
    manual_high: Mapped[float] = mapped_column(Float, nullable=False, default=75.0)
    abstain_rules: Mapped[dict | None] = mapped_column(JSON)
    require_process_trace: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ai_log_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_resubmit: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    max_answer_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    updated_by: Mapped[str | None] = mapped_column(String(36))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class EvidencePack(Base):
    __tablename__ = "evidence_packs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    submission_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("submissions.id"), nullable=False, index=True
    )
    detection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("detections.id"), nullable=False, index=True
    )
    route_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    abstain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    abstain_reason_enc: Mapped[str | None] = mapped_column(Text)
    feature_attribution: Mapped[list | None] = mapped_column(JSON)
    paragraph_evidence: Mapped[list | None] = mapped_column(JSON)
    suspicious_sentences: Mapped[list | None] = mapped_column(JSON)
    similar_sources: Mapped[list | None] = mapped_column(JSON)
    metadata_anomalies: Mapped[list | None] = mapped_column(JSON)
    limitations: Mapped[list | None] = mapped_column(JSON)
    engine_versions: Mapped[dict | None] = mapped_column(JSON)
    threshold_snapshot: Mapped[dict | None] = mapped_column(JSON)
    quote_enc: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Appeal(Base):
    __tablename__ = "appeals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    submission_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("submissions.id"), nullable=False, index=True
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    reason_enc: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="OPEN")
    evidence_snapshot_enc: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
