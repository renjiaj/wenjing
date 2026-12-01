"""管理接口：审计链校验、路由策略配置、可解释报告。"""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_roles
from app.api.v1.permissions import get_submission
from app.core.errors import AppException, ErrorCode, ForbiddenError
from app.core.response import success
from app.db.session import get_db
from app.models.course import Assignment, Course
from app.models.governance import EvidencePack, RoutingPolicy
from app.models.submission import Detection
from app.models.user import User
from app.services import audit, evidence_pack, explainability

router = APIRouter(prefix="/admin", tags=["管理"])

VALID_SCOPES = {"GLOBAL", "COURSE", "ASSIGNMENT"}


class PolicyUpsert(BaseModel):
    scope: str
    scope_id: str | None = None
    high_threshold: float | None = None
    manual_low: float | None = None
    manual_high: float | None = None
    abstain_rules: dict | None = None
    require_process_trace: bool | None = None
    ai_log_required: bool | None = None
    max_resubmit: int | None = None
    max_answer_attempts: int | None = None


def _policy_dict(policy: RoutingPolicy) -> dict:
    return {
        "id": policy.id,
        "scope": policy.scope,
        "scope_id": policy.scope_id,
        "high_threshold": policy.high_threshold,
        "manual_low": policy.manual_low,
        "manual_high": policy.manual_high,
        "abstain_rules": policy.abstain_rules,
        "require_process_trace": policy.require_process_trace,
        "ai_log_required": policy.ai_log_required,
        "max_resubmit": policy.max_resubmit,
        "max_answer_attempts": policy.max_answer_attempts,
        "updated_by": policy.updated_by,
    }


@router.get("/audit/verify")
async def verify_audit_chain(
    _: object = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await audit.verify_chain(db)
    return success(result)


async def _authorize_policy_write(
    db: AsyncSession, user: User, scope: str, scope_id: str | None
) -> None:
    if user.role == "admin":
        return
    if scope == "GLOBAL":
        raise ForbiddenError("仅管理员可配置全局策略")
    if scope == "COURSE" and scope_id:
        course = await db.get(Course, scope_id)
        if course and course.teacher_id == user.id:
            return
    if scope == "ASSIGNMENT" and scope_id:
        assignment = await db.get(Assignment, scope_id)
        if assignment:
            course = await db.get(Course, assignment.course_id)
            if course and course.teacher_id == user.id:
                return
    raise ForbiddenError("仅可配置本人课程或作业策略")


@router.get("/policies")
async def list_policies(
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(RoutingPolicy)
    if user.role == "teacher":
        course_ids = (
            await db.execute(select(Course.id).where(Course.teacher_id == user.id))
        ).scalars().all()
        assignment_ids = (
            await db.execute(
                select(Assignment.id).where(Assignment.course_id.in_(course_ids))
            )
        ).scalars().all() if course_ids else []
        stmt = stmt.where(
            (RoutingPolicy.scope == "GLOBAL")
            | ((RoutingPolicy.scope == "COURSE") & RoutingPolicy.scope_id.in_(course_ids))
            | (
                (RoutingPolicy.scope == "ASSIGNMENT")
                & RoutingPolicy.scope_id.in_(assignment_ids)
            )
        )
    rows = (await db.execute(stmt)).scalars().all()
    return success([_policy_dict(p) for p in rows])


@router.put("/policies")
async def upsert_policy(
    data: PolicyUpsert,
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    scope = data.scope.upper()
    if scope not in VALID_SCOPES:
        raise AppException(f"非法 scope：{data.scope}", ErrorCode.BAD_REQUEST, 400)
    if scope == "GLOBAL" and data.scope_id:
        raise AppException("GLOBAL 策略不应携带 scope_id", ErrorCode.BAD_REQUEST, 400)
    await _authorize_policy_write(db, user, scope, data.scope_id)

    scope_id = None if scope == "GLOBAL" else data.scope_id
    policy = await db.scalar(
        select(RoutingPolicy).where(
            RoutingPolicy.scope == scope, RoutingPolicy.scope_id == scope_id
        )
    )
    if policy is None:
        policy = RoutingPolicy(scope=scope, scope_id=scope_id)
        db.add(policy)

    for field in (
        "high_threshold",
        "manual_low",
        "manual_high",
        "abstain_rules",
        "require_process_trace",
        "ai_log_required",
        "max_resubmit",
        "max_answer_attempts",
    ):
        value = getattr(data, field)
        if value is not None:
            setattr(policy, field, value)
    policy.updated_by = user.id

    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="policy.update",
        target=f"policy:{scope}:{scope_id}",
        payload={"high_threshold": policy.high_threshold},
    )
    await db.commit()
    return success(_policy_dict(policy), "策略已更新")


@router.get("/explainability/{submission_id}")
async def explainability_report(
    submission_id: str,
    format: str = Query(default="json"),
    _: object = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, submission_id)
    detection = await db.scalar(
        select(Detection)
        .where(Detection.submission_id == submission.id)
        .order_by(Detection.created_at.desc())
        .limit(1)
    )
    pack = await db.scalar(
        select(EvidencePack)
        .where(EvidencePack.submission_id == submission.id)
        .order_by(EvidencePack.created_at.desc())
        .limit(1)
    )
    detection_dict = (
        {
            "route_tier": detection.route_tier,
            "confidence": detection.confidence,
            "abstain": detection.abstain,
            "degraded": detection.degraded,
        }
        if detection
        else {}
    )
    evidence_dict = (
        evidence_pack.to_evidence_dict(pack, include_quotes=False) if pack else {}
    )
    report = explainability.build_report(
        submission_id=submission.id,
        status=submission.status,
        detection=detection_dict,
        evidence=evidence_dict,
        format=format,
    )
    await audit.append(
        db,
        actor="admin",
        action="explainability.view",
        target=f"submission:{submission.id}",
        payload={"format": format},
    )
    await db.commit()
    if format == "md":
        return success({"format": "md", "markdown": report})
    return success(report)
