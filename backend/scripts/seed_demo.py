"""演示数据种子脚本（幂等）。

覆盖三种典型画面：
1) 高 AI 率被打回（议论文写作 v1）；
2) 改稿后通过（同作业 v2，prev_id 指向 v1）；
3) 答题通过（读后感写作 → 出题 → 答题通过 → COMPLETED）。

用法（在 backend 目录，需注入 APP_MASTER_KEY）：
    APP_MASTER_KEY=<base64-32B> python scripts/seed_demo.py
"""

import asyncio
import hashlib
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.crypto import encrypt_text, ensure_configured  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import async_session_factory, engine  # noqa: E402
from app.models.course import Assignment, Course  # noqa: E402
from app.models.governance import EvidencePack  # noqa: E402
from app.models.process import ProcessEvent  # noqa: E402
from app.models.submission import Detection, Submission  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.workflow import Answer, Question, Review  # noqa: E402
from app.services import (  # noqa: E402
    detection_service,
    evidence_pack,
    parser,
    process_trace,
    question_generator,
    state_machine,
)
from app.services.bootstrap import bootstrap_admin  # noqa: E402
from app.services.policy import resolve_policy  # noqa: E402

AI_TEXT = (
    "首先，人工智能技术正在快速发展。其次，人工智能技术正在深刻改变社会。"
    "此外，人工智能技术正在广泛赋能教育。与此同时，人工智能技术正在持续推进创新。"
    "因此，人工智能技术正在不断提升效率。从而，人工智能技术正在加速产业升级。"
    "值得注意的是，人工智能技术正在重塑工作方式。进一步来说，人工智能技术正在优化资源配置。"
    "综上所述，人工智能技术正在创造新的价值。总而言之，人工智能技术正在带来深远影响。"
    "由此可见，人工智能技术正在推动社会进步。综上所述，人工智能技术正在形成新的格局。"
)
HUMAN_TEXT = (
    "说实话，我一开始压根没打算聊这个。后来出了件挺有意思的事：隔壁小孩忽然问我，"
    "AI 会不会把作文全包了？我当时愣住，随口说“看你怎么用它”。这问题听着简单，细想却扎心。"
    "我见过有人把大模型当万能钥匙，什么都往里塞，交上来的东西却干巴巴的，像嚼了三天的馒头。"
    "也见过另一些人，他们只把 AI 当字典、当草稿纸，查完、写完、删掉，最后落笔的仍旧是自己的话。"
    "差别到底在哪？大概就在于，你有没有真的动脑子，愿不愿意为那几句话负责。"
    "所以啊，工具本身没有对错——这话听着老套，可确实如此。会用的人，把它当拐杖；"
    "不会用的人，被它牵着鼻子走……你说，是不是这个理儿？"
)
HUMAN_TEXT_V2 = HUMAN_TEXT + "补充：我又把稿子读了一遍，删掉了几句空话，让观点更干脆。"
SHORT_TEXT = "这一段文字很短，只用于演示证据不足时平台弃权，它的中文字符数不足两百。"

TEACHER = ("teacher_demo", "Teacher123!")
STUDENT1 = ("student_demo1", "Student123!")
STUDENT2 = ("student_demo2", "Student123!")


async def _ensure_user(session, username: str, password: str, role: str, display: str) -> User:
    user = await session.scalar(select(User).where(User.username == username))
    if user is not None:
        return user
    user = User(
        id=str(uuid.uuid4()),
        username=username,
        password_hash=hash_password(password),
        role=role,
        display_name=display,
        is_active=True,
        must_change_password=False,
    )
    session.add(user)
    await session.flush()
    return user


async def _ensure_course(session, teacher: User) -> Course:
    course = await session.scalar(select(Course).where(Course.code == "WJ101"))
    if course is not None:
        return course
    course = Course(
        id=str(uuid.uuid4()),
        name="大学写作与表达",
        code="WJ101",
        teacher_id=teacher.id,
        description="演示课程",
    )
    session.add(course)
    await session.flush()
    return course


async def _ensure_assignment(session, course: Course, teacher: User, title: str) -> Assignment:
    item = await session.scalar(
        select(Assignment).where(
            Assignment.course_id == course.id, Assignment.title == title
        )
    )
    if item is not None:
        return item
    item = Assignment(
        id=str(uuid.uuid4()),
        course_id=course.id,
        title=title,
        description="演示作业",
        created_by=teacher.id,
    )
    session.add(item)
    await session.flush()
    return item


def _persist_detection(session, submission_id: str, result: dict) -> Detection:
    det_id = str(uuid.uuid4())
    abstain_reason_enc = None
    if result.get("abstain_reason"):
        abstain_reason_enc = encrypt_text(
            result["abstain_reason"],
            table="detections",
            field="abstain_reason",
            record_id=det_id,
        )
    detection = Detection(
        id=det_id,
        submission_id=submission_id,
        stat_score=result["stat_score"],
        llm_score=result["llm_score"],
        final_score=result["final_score"],
        risk_level=result["risk_level"],
        confidence=result["confidence"],
        route_tier=result["route_tier"],
        abstain=result["abstain"],
        abstain_reason_enc=abstain_reason_enc,
        features=result["features"],
        paragraphs=result["paragraphs"],
        suggestions=result["suggestions"],
        degraded=result["degraded"],
        engine_versions=result["engine_versions"],
        threshold_snapshot=result["threshold_snapshot"],
        latency_ms=result["latency_ms"],
    )
    session.add(detection)
    return detection


async def _ensure_version(
    session,
    assignment: Assignment,
    student: User,
    version: int,
    prev: Submission | None,
    text: str,
    filename: str,
) -> Submission:
    existing = await session.scalar(
        select(Submission).where(
            Submission.assignment_id == assignment.id,
            Submission.student_id == student.id,
            Submission.version == version,
        )
    )
    if existing is not None:
        return existing

    parsed = parser.parse_text(text, filename)
    policy = await resolve_policy(
        session, course_id=assignment.course_id, assignment_id=assignment.id
    )
    result = await detection_service.run_detection(parsed, policy=policy)
    submission_id = str(uuid.uuid4())
    submission = Submission(
        id=submission_id,
        assignment_id=assignment.id,
        student_id=student.id,
        version=version,
        prev_id=prev.id if prev else None,
        original_filename=filename,
        content_enc=encrypt_text(
            parsed["text"], table="submissions", field="content", record_id=submission_id
        ),
        content_sha256=hashlib.sha256(parsed["text"].encode("utf-8")).hexdigest(),
        word_count=parsed["char_count"],
        status=state_machine.STATUS_SUBMITTED,
    )
    session.add(submission)
    await session.flush()

    detection = _persist_detection(session, submission.id, result)
    await session.flush()
    await evidence_pack.build_and_store(
        session, submission_id=submission.id, detection_id=detection.id, result=result
    )
    submission.ai_score = result["final_score"]
    target = (
        state_machine.STATUS_ARTICLE_REJECTED
        if result["final_score"] >= policy["thresholds"]["high_threshold"]
        else state_machine.STATUS_ARTICLE_PASSED
    )
    state_machine.transition(submission, target)
    return submission


async def _ensure_completed(session, submission: Submission) -> None:
    questions = (
        await session.execute(
            select(Question).where(Question.submission_id == submission.id)
        )
    ).scalars().all()
    if not questions:
        items = question_generator.generate_questions("")
        for index, item in enumerate(items):
            qid = str(uuid.uuid4())
            session.add(
                Question(
                    id=qid,
                    submission_id=submission.id,
                    question_type=item["question_type"],
                    stem_enc=encrypt_text(
                        item["stem"], table="questions", field="stem", record_id=qid
                    ),
                    options=item["options"],
                    reference_answer_enc=encrypt_text(
                        item["reference_answer"],
                        table="questions",
                        field="reference_answer",
                        record_id=qid,
                    ),
                    order_index=index,
                )
            )
        await session.flush()
        questions = (
            await session.execute(
                select(Question).where(Question.submission_id == submission.id)
            )
        ).scalars().all()

    for question in questions:
        exists = await session.scalar(
            select(Answer).where(
                Answer.question_id == question.id, Answer.status == "ANSWER_PASSED"
            )
        )
        if exists is None:
            aid = str(uuid.uuid4())
            session.add(
                Answer(
                    id=aid,
                    question_id=question.id,
                    student_id=submission.student_id,
                    content_enc=encrypt_text(
                        "示例回答：我用自己的话概括了观点，并说明了论证方式。",
                        table="answers",
                        field="content",
                        record_id=aid,
                    ),
                    ai_score=0.1,
                    relevance=0.9,
                    copy_ratio=0.1,
                    status="ANSWER_PASSED",
                    attempt_no=1,
                    reasons=[],
                )
            )
    await session.flush()

    if submission.status == state_machine.STATUS_ARTICLE_PASSED:
        state_machine.transition(submission, state_machine.STATUS_COMPLETED)


async def _ensure_process_event(session, submission: Submission, event_type: str, payload: str):
    exists = await session.scalar(
        select(ProcessEvent).where(
            ProcessEvent.submission_id == submission.id,
            ProcessEvent.event_type == event_type,
        )
    )
    if exists is None:
        await process_trace.append_event(
            session,
            submission_id=submission.id,
            student_id=submission.student_id,
            event_type=event_type,
            payload=payload,
        )


async def _ensure_review(session, submission: Submission) -> Review:
    review = await session.scalar(
        select(Review).where(Review.submission_id == submission.id)
    )
    if review is not None:
        return review
    detection = await session.scalar(
        select(Detection)
        .where(Detection.submission_id == submission.id)
        .order_by(Detection.created_at.desc())
        .limit(1)
    )
    pack = await session.scalar(
        select(EvidencePack)
        .where(EvidencePack.submission_id == submission.id)
        .order_by(EvidencePack.created_at.desc())
        .limit(1)
    )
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
        reviewer_id=None,
        route_tier=detection.route_tier if detection else "INSUFFICIENT_EVIDENCE",
        status="OPEN",
        evidence_snapshot_enc=snapshot_enc,
    )
    session.add(review)
    await session.flush()
    return review


async def seed() -> dict:
    ensure_configured()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as session:
        await bootstrap_admin(session)
        teacher = await _ensure_user(session, *TEACHER, "teacher", "演示教师")
        student1 = await _ensure_user(session, *STUDENT1, "student", "演示学生一")
        student2 = await _ensure_user(session, *STUDENT2, "student", "演示学生二")
        course = await _ensure_course(session, teacher)
        assignment_reject = await _ensure_assignment(session, course, teacher, "议论文写作")
        assignment_complete = await _ensure_assignment(session, course, teacher, "读后感写作")
        assignment_abstain = await _ensure_assignment(session, course, teacher, "短文本演示")

        v1 = await _ensure_version(
            session, assignment_reject, student1, 1, None, AI_TEXT, "v1.txt"
        )
        v2 = await _ensure_version(
            session, assignment_reject, student1, 2, v1, HUMAN_TEXT_V2, "v2.txt"
        )
        completed = await _ensure_version(
            session, assignment_complete, student2, 1, None, HUMAN_TEXT, "read.txt"
        )
        if completed.status == state_machine.STATUS_ARTICLE_PASSED:
            await _ensure_completed(session, completed)
        abstain = await _ensure_version(
            session, assignment_abstain, student2, 1, None, SHORT_TEXT, "short.txt"
        )

        await _ensure_process_event(session, v1, "NOTE", "初稿写作笔记")
        await _ensure_process_event(session, v2, "REFLECTION", "修改稿反思说明")
        review = await _ensure_review(session, v1)

        await session.commit()
        return {
            "course_id": course.id,
            "assignment_reject_id": assignment_reject.id,
            "assignment_complete_id": assignment_complete.id,
            "assignment_abstain_id": assignment_abstain.id,
            "rejected_submission_id": v1.id,
            "passed_submission_id": v2.id,
            "completed_submission_id": completed.id,
            "abstain_submission_id": abstain.id,
            "review_id": review.id,
            "teacher": TEACHER[0],
            "student1": STUDENT1[0],
            "student2": STUDENT2[0],
        }


def main() -> None:
    summary = asyncio.run(seed())
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
