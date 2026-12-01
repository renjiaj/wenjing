"""提交列表补充接口：按角色过滤（学生本人 / 教师本人课程 / 管理员全部）。"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.response import success
from app.db.session import get_db
from app.models.course import Assignment, Course
from app.models.submission import Detection, Submission
from app.models.user import User

router = APIRouter(prefix="/submissions", tags=["提交与检测"])


@router.get("")
async def list_my_submissions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(Submission)
    if user.role == "student":
        stmt = stmt.where(Submission.student_id == user.id)
    elif user.role == "teacher":
        stmt = (
            stmt.join(Assignment, Assignment.id == Submission.assignment_id)
            .join(Course, Course.id == Assignment.course_id)
            .where(Course.teacher_id == user.id)
        )
    stmt = stmt.order_by(Submission.created_at.desc())

    rows = (await db.execute(stmt)).scalars().all()
    items = []
    for submission in rows:
        detection = await db.scalar(
            select(Detection)
            .where(Detection.submission_id == submission.id)
            .order_by(Detection.created_at.desc())
            .limit(1)
        )
        assignment = await db.get(Assignment, submission.assignment_id)
        course = await db.get(Course, assignment.course_id) if assignment else None
        items.append(
            {
                "id": submission.id,
                "assignment_id": submission.assignment_id,
                "assignment_title": assignment.title if assignment else "",
                "course_name": course.name if course else "",
                "version": submission.version,
                "status": submission.status,
                "word_count": submission.word_count,
                "final_score": detection.final_score if detection else None,
                "route_tier": detection.route_tier if detection else None,
                "risk_level": detection.risk_level if detection else None,
                "created_at": submission.created_at.isoformat()
                if submission.created_at
                else None,
            }
        )
    return success(items)
