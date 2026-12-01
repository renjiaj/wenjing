"""作业接口：教师 CRUD；学生只读；设计建议与提交模板。"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user, require_roles
from app.api.v1.permissions import (
    get_assignment,
    get_course,
    require_assignment_owner,
    require_course_owner,
)
from app.core.response import success
from app.db.session import get_db
from app.models.course import Assignment, Course
from app.models.submission import Submission
from app.models.user import User
from app.models.workflow import Answer, Question
from app.services import audit, teaching_support

router = APIRouter(prefix="/assignments", tags=["作业"])


class AssignmentCreate(BaseModel):
    course_id: str
    title: str
    description: str | None = None


class AssignmentUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    is_active: bool | None = None


def assignment_dict(item: Assignment) -> dict:
    return {
        "id": item.id,
        "course_id": item.course_id,
        "title": item.title,
        "description": item.description,
        "is_active": item.is_active,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }


@router.get("")
async def list_assignments(
    course_id: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(Assignment).order_by(Assignment.created_at.desc())
    if course_id:
        stmt = stmt.where(Assignment.course_id == course_id)
    if user.role == "teacher":
        stmt = stmt.join(Course, Course.id == Assignment.course_id).where(
            Course.teacher_id == user.id
        )
    rows = (await db.execute(stmt)).scalars().all()
    return success([assignment_dict(a) for a in rows])


@router.post("")
async def create_assignment(
    data: AssignmentCreate,
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    course = await get_course(db, data.course_id)
    require_course_owner(course, user)
    assignment = Assignment(
        course_id=course.id,
        title=data.title,
        description=data.description,
        created_by=user.id,
    )
    db.add(assignment)
    await db.flush()
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="assignment.create",
        target=f"assignment:{assignment.id}",
        payload={"title": assignment.title},
    )
    await db.commit()
    return success(assignment_dict(assignment), "创建成功")


@router.get("/{assignment_id}")
async def get_assignment_detail(
    assignment_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    assignment = await get_assignment(db, assignment_id)
    return success(assignment_dict(assignment))


@router.put("/{assignment_id}")
async def update_assignment(
    assignment_id: str,
    data: AssignmentUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    assignment = await get_assignment(db, assignment_id)
    await require_assignment_owner(db, assignment, user)
    for field in ("title", "description", "is_active"):
        value = getattr(data, field)
        if value is not None:
            setattr(assignment, field, value)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="assignment.update",
        target=f"assignment:{assignment.id}",
    )
    await db.commit()
    return success(assignment_dict(assignment), "更新成功")


@router.delete("/{assignment_id}")
async def delete_assignment(
    assignment_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    assignment = await get_assignment(db, assignment_id)
    await require_assignment_owner(db, assignment, user)
    await db.delete(assignment)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="assignment.delete",
        target=f"assignment:{assignment_id}",
    )
    await db.commit()
    return success(None, "已删除")


@router.get("/{assignment_id}/design-suggestions")
async def design_suggestions(
    assignment_id: str,
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    assignment = await get_assignment(db, assignment_id)
    await require_assignment_owner(db, assignment, user)

    rejection_count = (
        await db.scalar(
            select(func.count())
            .select_from(Submission)
            .where(
                Submission.assignment_id == assignment_id,
                Submission.status == "ARTICLE_REJECTED",
            )
        )
    ) or 0
    types = (
        await db.execute(
            select(distinct(Question.question_type))
            .join(Submission, Submission.id == Question.submission_id)
            .where(Submission.assignment_id == assignment_id)
        )
    ).scalars().all()
    copy_avg = (
        await db.scalar(
            select(func.avg(Answer.copy_ratio))
            .join(Question, Question.id == Answer.question_id)
            .join(Submission, Submission.id == Question.submission_id)
            .where(Submission.assignment_id == assignment_id)
        )
    ) or 0.0

    result = teaching_support.design_suggestions(
        assignment_title=assignment.title,
        question_types=list(types),
        rejection_count=rejection_count,
        answer_copy_avg=float(copy_avg),
    )
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="assignment.design_suggestions",
        target=f"assignment:{assignment_id}",
    )
    await db.commit()
    return success(result)


@router.post("/{assignment_id}/templates")
async def create_templates(
    assignment_id: str,
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    assignment = await get_assignment(db, assignment_id)
    await require_assignment_owner(db, assignment, user)
    markdown = teaching_support.submission_templates()
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="assignment.templates",
        target=f"assignment:{assignment_id}",
    )
    await db.commit()
    return success({"markdown": markdown, "note": teaching_support.DISCLAIMER})
