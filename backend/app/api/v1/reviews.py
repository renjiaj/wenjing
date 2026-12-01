"""复核接口：队列、创建复核、结论留痕。"""

import json
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_roles
from app.api.v1.permissions import get_assignment, get_submission, require_assignment_owner
from app.core.crypto import encrypt_text
from app.core.errors import AppException, ErrorCode, NotFoundError
from app.core.response import success
from app.db.session import get_db
from app.models.course import Assignment, Course
from app.models.governance import EvidencePack
from app.models.submission import Detection, Submission
from app.models.user import User
from app.models.workflow import Review
from app.services import audit, evidence_pack

router = APIRouter(prefix="/reviews", tags=["复核"])

VALID_DECISIONS = {"CONFIRM", "EXCLUDE", "INTERVIEW", "ABSTAIN"}
QUEUE_ROUTES = {"HIGH_CONFIDENCE_SUSPICIOUS", "NEEDS_MANUAL_REVIEW"}


class ReviewCreate(BaseModel):
    submission_id: str


class ReviewDecision(BaseModel):
    decision: str
    comment: str | None = None


@router.get("/queue")
async def review_queue(
    route_tier: str | None = None,
    sort: str = "final_score",
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = (
        select(Detection, Submission)
        .join(Submission, Submission.id == Detection.submission_id)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .join(Course, Course.id == Assignment.course_id)
    )
    if route_tier:
        stmt = stmt.where(Detection.route_tier == route_tier)
    else:
        stmt = stmt.where(Detection.route_tier.in_(QUEUE_ROUTES))
    if user.role == "teacher":
        stmt = stmt.where(Course.teacher_id == user.id)
    if sort == "created_at":
        stmt = stmt.order_by(Detection.created_at.desc())
    else:
        stmt = stmt.order_by(Detection.final_score.desc())

    rows = (await db.execute(stmt)).all()
    items = [
        {
            "submission_id": submission.id,
            "detection_id": detection.id,
            "route_tier": detection.route_tier,
            "final_score": detection.final_score,
            "confidence": detection.confidence,
            "status": submission.status,
        }
        for detection, submission in rows
    ]
    return success(items)


@router.post("")
async def create_review(
    data: ReviewCreate,
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, data.submission_id)
    assignment = await get_assignment(db, submission.assignment_id)
    await require_assignment_owner(db, assignment, user)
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
    route_tier = detection.route_tier if detection else "INSUFFICIENT_EVIDENCE"
    review_id = str(uuid.uuid4())
    snapshot_enc = None
    if pack is not None:
        snapshot = evidence_pack.build_snapshot(pack, include_quotes=True)
        snapshot_enc = encrypt_text(
            json.dumps(snapshot, ensure_ascii=False),
            table="reviews",
            field="evidence_snapshot",
            record_id=review_id,
        )
    review = Review(
        id=review_id,
        submission_id=submission.id,
        reviewer_id=user.id,
        route_tier=route_tier,
        status="OPEN",
        evidence_snapshot_enc=snapshot_enc,
    )
    db.add(review)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="review.create",
        target=f"submission:{submission.id}",
        payload={"route_tier": route_tier},
    )
    await db.commit()
    return success(
        {"review_id": review.id, "submission_id": submission.id, "route_tier": route_tier},
        "复核任务已创建",
    )


@router.post("/{review_id}/decide")
async def decide_review(
    review_id: str,
    data: ReviewDecision,
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    review = await db.get(Review, review_id)
    if review is None:
        raise NotFoundError("复核任务不存在")
    if data.decision not in VALID_DECISIONS:
        raise AppException(
            f"非法复核结论：{data.decision}，允许 {sorted(VALID_DECISIONS)}",
            ErrorCode.BAD_REQUEST,
            400,
        )
    if data.comment and len(data.comment) > 2000:
        raise AppException("批注长度不能超过 2000 字", ErrorCode.BAD_REQUEST, 400)
    submission = await get_submission(db, review.submission_id)
    assignment = await get_assignment(db, submission.assignment_id)
    await require_assignment_owner(db, assignment, user)

    review.decision = data.decision
    review.status = "DECIDED"
    if data.comment:
        review.comment_enc = encrypt_text(
            data.comment, table="reviews", field="comment", record_id=review.id
        )
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="review.decide",
        target=f"review:{review.id}",
        payload={"decision": data.decision, "submission_id": submission.id},
    )
    await db.commit()
    return success(
        {
            "review_id": review.id,
            "decision": review.decision,
            "status": review.status,
            "submission_status": submission.status,
        },
        "复核结论已留痕",
    )
