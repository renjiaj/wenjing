"""对象级权限辅助。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ForbiddenError, NotFoundError
from app.models.course import Assignment, Course
from app.models.submission import Submission
from app.models.user import User


async def get_course(db: AsyncSession, course_id: str) -> Course:
    course = await db.get(Course, course_id)
    if course is None:
        raise NotFoundError("课程不存在")
    return course


async def get_assignment(db: AsyncSession, assignment_id: str) -> Assignment:
    assignment = await db.get(Assignment, assignment_id)
    if assignment is None:
        raise NotFoundError("作业不存在")
    return assignment


async def get_submission(db: AsyncSession, submission_id: str) -> Submission:
    submission = await db.get(Submission, submission_id)
    if submission is None:
        raise NotFoundError("提交不存在")
    return submission


def require_course_owner(course: Course, user: User) -> None:
    """仅任课教师或管理员可操作课程。"""
    if user.role == "admin" or (user.role == "teacher" and course.teacher_id == user.id):
        return
    raise ForbiddenError("仅任课教师或管理员可操作该课程")


async def require_assignment_owner(
    db: AsyncSession, assignment: Assignment, user: User
) -> Course:
    """校验当前用户是否为作业所属课程的任课教师或管理员。"""
    course = await get_course(db, assignment.course_id)
    require_course_owner(course, user)
    return course


async def require_submission_access(
    db: AsyncSession, submission: Submission, user: User
) -> Course | None:
    """学生本人、任课教师、管理员可访问；返回教师/管理员对应的课程。"""
    if user.role == "admin":
        return None
    if user.role == "student" and submission.student_id == user.id:
        return None
    if user.role == "teacher":
        assignment = await get_assignment(db, submission.assignment_id)
        course = await get_course(db, assignment.course_id)
        if course.teacher_id == user.id:
            return course
    raise ForbiddenError("无权访问该提交")
