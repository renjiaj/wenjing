"""统计接口：总览与聚合风险趋势（教师仅统计本人课程，不暴露个体）。"""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_roles
from app.core.response import success
from app.db.session import get_db
from app.models.course import Assignment, Course
from app.models.submission import Detection, Submission
from app.models.user import User

router = APIRouter(prefix="/stats", tags=["统计"])


async def _scoped_submissions(db: AsyncSession, user: User) -> list[Submission]:
    stmt = (
        select(Submission)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .join(Course, Course.id == Assignment.course_id)
    )
    if user.role == "teacher":
        stmt = stmt.where(Course.teacher_id == user.id)
    return list((await db.execute(stmt)).scalars().all())


@router.get("/overview")
async def overview(
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submissions = await _scoped_submissions(db, user)
    total = len(submissions)

    def count(status: str) -> int:
        return sum(1 for item in submissions if item.status == status)

    passed = count("ARTICLE_PASSED")
    rejected = count("ARTICLE_REJECTED")
    completed = count("COMPLETED")
    manual = count("MANUAL_REVIEW")

    ids = [item.id for item in submissions]
    avg_score = 0.0
    if ids:
        avg = await db.scalar(
            select(func.avg(Detection.final_score)).where(
                Detection.submission_id.in_(ids)
            )
        )
        avg_score = round(float(avg), 2) if avg is not None else 0.0

    pass_rate = round((passed + completed) / total, 4) if total else 0.0
    return success(
        {
            "total_submissions": total,
            "article_passed": passed,
            "article_rejected": rejected,
            "completed": completed,
            "manual_review": manual,
            "pass_rate": pass_rate,
            "avg_final_score": avg_score,
            "rejection_distribution": {
                "ARTICLE_REJECTED": rejected,
                "MANUAL_REVIEW": manual,
            },
        }
    )


@router.get("/risk-trends")
async def risk_trends(
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = (
        select(Course.id, Course.name, Detection.risk_level, func.count(Detection.id))
        .join(Assignment, Assignment.course_id == Course.id)
        .join(Submission, Submission.assignment_id == Assignment.id)
        .join(Detection, Detection.submission_id == Submission.id)
        .group_by(Course.id, Course.name, Detection.risk_level)
    )
    if user.role == "teacher":
        stmt = stmt.where(Course.teacher_id == user.id)
    rows = (await db.execute(stmt)).all()
    distribution = [
        {
            "course_id": course_id,
            "course_name": course_name,
            "risk_level": risk_level,
            "count": value,
        }
        for course_id, course_name, risk_level, value in rows
    ]
    return success(
        {
            "group_by": "course",
            "distribution": distribution,
            "note": "仅聚合统计，不暴露个体。",
        }
    )
