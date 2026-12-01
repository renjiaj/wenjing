"""课程接口：教师 CRUD，学生只读。"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user, require_roles
from app.api.v1.permissions import get_course, require_course_owner
from app.core.response import success
from app.db.session import get_db
from app.models.course import Course
from app.models.user import User
from app.services import audit

router = APIRouter(prefix="/courses", tags=["课程"])


class CourseCreate(BaseModel):
    name: str
    code: str | None = None
    description: str | None = None
    teacher_id: str | None = None


class CourseUpdate(BaseModel):
    name: str | None = None
    code: str | None = None
    description: str | None = None


def course_dict(course: Course) -> dict:
    return {
        "id": course.id,
        "name": course.name,
        "code": course.code,
        "teacher_id": course.teacher_id,
        "description": course.description,
        "created_at": course.created_at.isoformat() if course.created_at else None,
    }


@router.get("")
async def list_courses(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> dict:
    stmt = select(Course).order_by(Course.created_at.desc())
    if user.role == "teacher":
        stmt = stmt.where(Course.teacher_id == user.id)
    rows = (await db.execute(stmt)).scalars().all()
    return success([course_dict(c) for c in rows])


@router.post("")
async def create_course(
    data: CourseCreate,
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    teacher_id = data.teacher_id if (user.role == "admin" and data.teacher_id) else user.id
    course = Course(
        name=data.name,
        code=data.code,
        description=data.description,
        teacher_id=teacher_id,
    )
    db.add(course)
    await db.flush()
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="course.create",
        target=f"course:{course.id}",
        payload={"name": course.name},
    )
    await db.commit()
    return success(course_dict(course), "创建成功")


@router.get("/{course_id}")
async def get_course_detail(
    course_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    course = await get_course(db, course_id)
    return success(course_dict(course))


@router.put("/{course_id}")
async def update_course(
    course_id: str,
    data: CourseUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    course = await get_course(db, course_id)
    require_course_owner(course, user)
    for field in ("name", "code", "description"):
        value = getattr(data, field)
        if value is not None:
            setattr(course, field, value)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="course.update",
        target=f"course:{course.id}",
    )
    await db.commit()
    return success(course_dict(course), "更新成功")


@router.delete("/{course_id}")
async def delete_course(
    course_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    course = await get_course(db, course_id)
    require_course_owner(course, user)
    await db.delete(course)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="course.delete",
        target=f"course:{course_id}",
    )
    await db.commit()
    return success(None, "已删除")
