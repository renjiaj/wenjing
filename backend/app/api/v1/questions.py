"""答题接口：提交答案（检测 AI 率/切题度/重合度）、教师编辑题目。"""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_roles
from app.api.v1.permissions import (
    get_assignment,
    get_submission,
    require_assignment_owner,
    require_submission_access,
)
from app.core.crypto import decrypt_text, encrypt_text
from app.core.errors import AppException, ErrorCode, ForbiddenError, NotFoundError
from app.core.response import success
from app.db.session import get_db
from app.models.user import User
from app.models.workflow import Answer, Question
from app.services import answer_detector, audit, state_machine
from app.services.policy import resolve_policy

router = APIRouter(prefix="/questions", tags=["答题"])

ANSWER_PASSED = "ANSWER_PASSED"
ANSWER_REJECTED = "ANSWER_REJECTED"


class AnswerCreate(BaseModel):
    content: str


class QuestionUpdate(BaseModel):
    stem: str | None = None
    reference_answer: str | None = None
    options: list | None = None


async def _all_questions_passed(db: AsyncSession, submission_id: str) -> bool:
    question_ids = (
        await db.execute(select(Question.id).where(Question.submission_id == submission_id))
    ).scalars().all()
    if not question_ids:
        return False
    for question_id in question_ids:
        passed = await db.scalar(
            select(func.count())
            .select_from(Answer)
            .where(Answer.question_id == question_id, Answer.status == ANSWER_PASSED)
        )
        if not passed:
            return False
    return True


@router.post("/{question_id}/answers")
async def submit_answer(
    question_id: str,
    data: AnswerCreate,
    user: User = Depends(require_roles("student", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    question = await db.get(Question, question_id)
    if question is None:
        raise NotFoundError("题目不存在")
    submission = await get_submission(db, question.submission_id)
    await require_submission_access(db, submission, user)
    if submission.student_id != user.id and user.role != "admin":
        raise ForbiddenError("仅提交本人可作答")
    if submission.status not in (
        state_machine.STATUS_ARTICLE_PASSED,
        state_machine.STATUS_COMPLETED,
    ):
        raise AppException(
            f"当前状态 {submission.status} 不可答题", ErrorCode.STATE_INVALID, 409
        )

    assignment = await get_assignment(db, submission.assignment_id)
    policy = await resolve_policy(
        db, course_id=assignment.course_id, assignment_id=assignment.id
    )
    max_attempts = policy["thresholds"]["max_answer_attempts"]
    used = (
        await db.scalar(
            select(func.count())
            .select_from(Answer)
            .where(
                Answer.question_id == question_id,
                Answer.student_id == user.id,
            )
        )
    ) or 0
    attempt_no = used + 1
    if attempt_no > max_attempts:
        state_machine.transition(submission, state_machine.STATUS_MANUAL_REVIEW)
        await audit.append(
            db,
            actor=f"user:{user.id}",
            action="answer.max_attempts",
            target=f"submission:{submission.id}",
        )
        await db.commit()
        raise AppException(
            "超过最大答题次数，已转人工复核", ErrorCode.STATE_INVALID, 409
        )

    if len(data.content) > 5000:
        raise AppException("答案长度不能超过 5000 字", ErrorCode.BAD_REQUEST, 400)

    article_text = decrypt_text(
        submission.content_enc,
        table="submissions",
        field="content",
        record_id=submission.id,
    )
    reference = decrypt_text(
        question.reference_answer_enc,
        table="questions",
        field="reference_answer",
        record_id=question.id,
    )
    min_chars = 0 if question.question_type == "SINGLE_CHOICE" else answer_detector.ANSWER_MIN_CHARS
    assessment = answer_detector.assess_answer(
        data.content,
        reference_answer=reference,
        article_text=article_text,
        min_chars=min_chars,
    )
    status = ANSWER_PASSED if assessment["passed"] else ANSWER_REJECTED

    answer_id = str(uuid.uuid4())
    answer = Answer(
        id=answer_id,
        question_id=question.id,
        student_id=user.id,
        content_enc=encrypt_text(
            data.content, table="answers", field="content", record_id=answer_id
        ),
        ai_score=assessment["ai_score"],
        relevance=assessment["relevance"],
        copy_ratio=assessment["copy_ratio"],
        status=status,
        attempt_no=attempt_no,
        reasons=assessment["reasons"],
    )
    db.add(answer)

    if not assessment["passed"] and attempt_no >= max_attempts:
        state_machine.transition(submission, state_machine.STATUS_MANUAL_REVIEW)
    if assessment["passed"] and await _all_questions_passed(db, submission.id):
        state_machine.transition(submission, state_machine.STATUS_COMPLETED)

    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="answer.submit",
        target=f"question:{question.id}",
        payload={"status": status, "attempt_no": attempt_no},
    )
    await db.commit()
    return success(
        {
            "answer_id": answer_id,
            "question_id": question.id,
            "status": status,
            "attempt_no": attempt_no,
            "ai_score": assessment["ai_score"],
            "relevance": assessment["relevance"],
            "copy_ratio": assessment["copy_ratio"],
            "reasons": assessment["reasons"],
            "submission_status": submission.status,
        },
        "答题完成" if assessment["passed"] else "答案未通过，请修改后重答",
    )


@router.put("/{question_id}")
async def update_question(
    question_id: str,
    data: QuestionUpdate,
    user: User = Depends(require_roles("teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    question = await db.get(Question, question_id)
    if question is None:
        raise NotFoundError("题目不存在")
    submission = await get_submission(db, question.submission_id)
    assignment = await get_assignment(db, submission.assignment_id)
    await require_assignment_owner(db, assignment, user)

    if data.stem is not None:
        question.stem_enc = encrypt_text(
            data.stem, table="questions", field="stem", record_id=question.id
        )
    if data.reference_answer is not None:
        question.reference_answer_enc = encrypt_text(
            data.reference_answer,
            table="questions",
            field="reference_answer",
            record_id=question.id,
        )
    if data.options is not None:
        question.options = data.options
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="question.update",
        target=f"question:{question.id}",
    )
    await db.commit()
    return success(
        {
            "id": question.id,
            "stem": decrypt_text(
                question.stem_enc, table="questions", field="stem", record_id=question.id
            ),
            "options": question.options,
        },
        "题目已更新",
    )
