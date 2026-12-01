"""可观测性指标接口（仅管理员）。"""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_roles
from app.core import metrics
from app.core.response import success
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.submission import Detection, Submission
from app.models.workflow import Review

router = APIRouter(tags=["可观测性"])


@router.get("/metrics")
async def get_metrics(
    _: object = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    base = metrics.snapshot()

    detections_total = await db.scalar(select(func.count()).select_from(Detection)) or 0
    avg_latency = await db.scalar(select(func.avg(Detection.latency_ms)))
    route_rows = (
        await db.execute(
            select(Detection.route_tier, func.count()).group_by(Detection.route_tier)
        )
    ).all()
    route_distribution = {tier: count for tier, count in route_rows}
    abstain_total = (
        await db.scalar(
            select(func.count()).select_from(Detection).where(Detection.abstain.is_(True))
        )
    ) or 0
    degraded_total = (
        await db.scalar(
            select(func.count()).select_from(Detection).where(Detection.degraded.is_(True))
        )
    ) or 0
    evidence_exports = (
        await db.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.action == "evidence.export")
        )
    ) or 0
    manual_queue = (
        await db.scalar(
            select(func.count())
            .select_from(Submission)
            .where(Submission.status == "MANUAL_REVIEW")
        )
    ) or 0

    reviewed = (
        await db.execute(
            select(Review.created_at, Review.updated_at).where(Review.status == "DECIDED")
        )
    ).all()
    durations = [
        (updated - created).total_seconds() * 1000
        for created, updated in reviewed
        if created is not None and updated is not None
    ]
    review_avg_latency = round(sum(durations) / len(durations), 2) if durations else 0.0

    return success(
        {
            "requests_total": base["requests_total"],
            "requests_by_status": base["requests_by_status"],
            "detections_total": int(detections_total),
            "avg_detection_latency_ms": round(float(avg_latency), 2)
            if avg_latency is not None
            else 0.0,
            "llm_failures": base["llm_failures"],
            "degraded_total": int(degraded_total),
            "route_tier_distribution": route_distribution,
            "abstain_total": int(abstain_total),
            "abstain_rate": round(abstain_total / detections_total, 4)
            if detections_total
            else 0.0,
            "manual_review_queue_length": int(manual_queue),
            "teacher_review_avg_latency_ms": review_avg_latency,
            "evidence_export_count": int(evidence_exports),
        }
    )
