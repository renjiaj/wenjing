"""提交核心接口：上传检测、重提交、详情、趋势、出题、证据、导出、过程留痕。"""

import hashlib
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user, require_roles
from app.api.v1.permissions import (
    get_assignment,
    get_submission,
    require_submission_access,
)
from app.core.crypto import decrypt_text, encrypt_text
from app.core.errors import ForbiddenError, NotFoundError
from app.core.response import success
from app.db.session import get_db
from app.models.governance import EvidencePack
from app.models.submission import Detection, Submission
from app.models.user import User
from app.models.workflow import Question
from app.services import (
    audit,
    detection_service,
    evidence_pack,
    parser,
    process_trace,
    question_generator,
    state_machine,
)
from app.services.policy import resolve_policy

router = APIRouter(prefix="/submissions", tags=["提交与检测"])


def _submission_dict(item: Submission, *, content: str | None = None) -> dict:
    data = {
        "id": item.id,
        "assignment_id": item.assignment_id,
        "student_id": item.student_id,
        "version": item.version,
        "prev_id": item.prev_id,
        "original_filename": item.original_filename,
        "content_sha256": item.content_sha256,
        "word_count": item.word_count,
        "status": item.status,
        "ai_score": item.ai_score,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }
    if content is not None:
        data["content"] = content
    return data


def _detection_dict(item: Detection) -> dict:
    return {
        "id": item.id,
        "submission_id": item.submission_id,
        "stat_score": item.stat_score,
        "llm_score": item.llm_score,
        "final_score": item.final_score,
        "risk_level": item.risk_level,
        "confidence": item.confidence,
        "route_tier": item.route_tier,
        "abstain": item.abstain,
        "degraded": item.degraded,
        "engine_versions": item.engine_versions,
        "threshold_snapshot": item.threshold_snapshot,
        "latency_ms": item.latency_ms,
        "suggestions": item.suggestions or [],
        "paragraphs": item.paragraphs or [],
        "features": item.features or [],
    }


def _save_detection(db: AsyncSession, submission_id: str, result: dict) -> Detection:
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
    db.add(detection)
    return detection


def _latest_evidence_pack(rows: list[EvidencePack]) -> EvidencePack | None:
    return rows[0] if rows else None


async def _load_latest_pack(db: AsyncSession, submission_id: str) -> EvidencePack | None:
    rows = (
        await db.execute(
            select(EvidencePack)
            .where(EvidencePack.submission_id == submission_id)
            .order_by(EvidencePack.created_at.desc())
        )
    ).scalars().all()
    return _latest_evidence_pack(rows)


def _evidence_markdown(snapshot: dict) -> str:
    features = snapshot.get("feature_attribution") or []
    feature_lines = (
        "\n".join(
            f"- {f.get('key')}: score={f.get('score')}, contribution={f.get('contribution')}"
            for f in features
        )
        or "- 无"
    )
    limitations = "\n".join(f"- {x}" for x in snapshot.get("limitations") or []) or "- 无"
    return (
        f"# 证据快照：{snapshot['submission_id']}\n\n"
        f"- 复核路由：{snapshot['route_tier']}\n"
        f"- 置信度：{snapshot['confidence']}\n"
        f"- 是否弃权：{snapshot['abstain']}\n"
        f"- 弃权原因：{snapshot.get('abstain_reason') or '无'}\n"
        f"- 记录时间：{snapshot.get('created_at')}\n\n"
        f"## 特征归因\n{feature_lines}\n\n"
        f"## 局限\n{limitations}\n\n"
        f"> 本快照为导出时点的既有证据，不重新计算，不可篡改；不构成学术不端结论。\n"
    )


async def _create_version(
    db: AsyncSession,
    *,
    assignment,
    student_id: str,
    filename: str | None,
    parsed: dict,
) -> tuple[Submission, dict]:
    policy = await resolve_policy(
        db, course_id=assignment.course_id, assignment_id=assignment.id
    )
    latest = await db.scalar(
        select(Submission)
        .where(
            Submission.assignment_id == assignment.id,
            Submission.student_id == student_id,
        )
        .order_by(Submission.version.desc())
        .limit(1)
    )
    version = 1 if latest is None else latest.version + 1
    prev_id = latest.id if latest else None

    content_sha256 = hashlib.sha256(parsed["text"].encode("utf-8")).hexdigest()
    submission_id = str(uuid.uuid4())
    submission = Submission(
        id=submission_id,
        assignment_id=assignment.id,
        student_id=student_id,
        version=version,
        prev_id=prev_id,
        original_filename=filename,
        content_enc=encrypt_text(
            parsed["text"], table="submissions", field="content", record_id=submission_id
        ),
        content_sha256=content_sha256,
        word_count=parsed["char_count"],
        status=state_machine.STATUS_SUBMITTED,
    )
    db.add(submission)
    await db.flush()

    # 超过最大重提交次数：直接转人工复核，不再检测
    if version > policy["thresholds"]["max_resubmit"]:
        state_machine.transition(submission, state_machine.STATUS_MANUAL_REVIEW)
        await audit.append(
            db,
            actor=f"user:{student_id}",
            action="submission.max_resubmit_exceeded",
            target=f"submission:{submission.id}",
            payload={"version": version},
        )
        return submission, {"max_resubmit_exceeded": True}

    result = await detection_service.run_detection(parsed, policy=policy)
    detection = _save_detection(db, submission.id, result)
    await db.flush()
    pack = await evidence_pack.build_and_store(
        db, submission_id=submission.id, detection_id=detection.id, result=result
    )
    submission.ai_score = result["final_score"]
    target = (
        state_machine.STATUS_ARTICLE_REJECTED
        if result["final_score"] >= policy["thresholds"]["high_threshold"]
        else state_machine.STATUS_ARTICLE_PASSED
    )
    state_machine.transition(submission, target)
    await audit.append(
        db,
        actor=f"user:{student_id}",
        action="submission.detect",
        target=f"submission:{submission.id}",
        payload={
            "final_score": result["final_score"],
            "route_tier": result["route_tier"],
            "degraded": result["degraded"],
        },
    )
    return submission, {
        "detection": _detection_dict(detection),
        "evidence": evidence_pack.to_evidence_dict(pack, include_quotes=False),
    }


@router.post("")
async def create_submission(
    assignment_id: str = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(require_roles("student", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    assignment = await get_assignment(db, assignment_id)
    raw = await file.read()
    parsed = parser.parse_bytes(raw, file.filename or "upload.txt")

    content_sha256 = hashlib.sha256(parsed["text"].encode("utf-8")).hexdigest()
    duplicate = await db.scalar(
        select(Submission).where(
            Submission.assignment_id == assignment.id,
            Submission.student_id == user.id,
            Submission.content_sha256 == content_sha256,
        )
    )
    if duplicate is not None:
        return success(
            {"submission_id": duplicate.id, "duplicate": True},
            "与历史版本完全相同，已跳过重复检测",
        )

    submission, extra = await _create_version(
        db,
        assignment=assignment,
        student_id=user.id,
        filename=file.filename,
        parsed=parsed,
    )
    await db.commit()
    return success({"submission": _submission_dict(submission), **extra}, "提交完成")


@router.post("/{submission_id}/resubmit")
async def resubmit(
    submission_id: str,
    file: UploadFile = File(...),
    user: User = Depends(require_roles("student", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    previous = await get_submission(db, submission_id)
    if user.role != "admin" and previous.student_id != user.id:
        raise ForbiddenError("仅提交本人可重提交")
    assignment = await get_assignment(db, previous.assignment_id)
    raw = await file.read()
    parsed = parser.parse_bytes(raw, file.filename or "resubmit.txt")

    content_sha256 = hashlib.sha256(parsed["text"].encode("utf-8")).hexdigest()
    if content_sha256 == previous.content_sha256:
        return success(
            {"submission_id": previous.id, "duplicate": True},
            "与历史版本完全相同，已跳过重复检测",
        )

    submission, extra = await _create_version(
        db,
        assignment=assignment,
        student_id=previous.student_id,
        filename=file.filename,
        parsed=parsed,
    )
    await db.commit()
    message = "已转人工复核（超过最大重提交次数）" if extra.get(
        "max_resubmit_exceeded"
    ) else "重提交完成"
    return success({"submission": _submission_dict(submission), **extra}, message)


@router.get("/{submission_id}")
async def get_submission_detail(
    submission_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, submission_id)
    await require_submission_access(db, submission, user)
    content = decrypt_text(
        submission.content_enc,
        table="submissions",
        field="content",
        record_id=submission.id,
    )
    detection = await db.scalar(
        select(Detection)
        .where(Detection.submission_id == submission.id)
        .order_by(Detection.created_at.desc())
        .limit(1)
    )
    pack = await _load_latest_pack(db, submission.id)
    versions = (
        await db.execute(
            select(Submission.version, Submission.status)
            .where(
                Submission.assignment_id == submission.assignment_id,
                Submission.student_id == submission.student_id,
            )
            .order_by(Submission.version)
        )
    ).all()
    return success(
        {
            "submission": _submission_dict(submission, content=content),
            "detection": _detection_dict(detection) if detection else None,
            "evidence_summary": (
                evidence_pack.to_evidence_dict(pack, include_quotes=False) if pack else None
            ),
            "versions": [{"version": v, "status": s} for v, s in versions],
        }
    )


@router.get("/{submission_id}/trend")
async def get_submission_trend(
    submission_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, submission_id)
    await require_submission_access(db, submission, user)
    rows = (
        await db.execute(
            select(Submission)
            .where(
                Submission.assignment_id == submission.assignment_id,
                Submission.student_id == submission.student_id,
            )
            .order_by(Submission.version)
        )
    ).scalars().all()
    points = []
    for item in rows:
        latest = await db.scalar(
            select(Detection.final_score)
            .where(Detection.submission_id == item.id)
            .order_by(Detection.created_at.desc())
            .limit(1)
        )
        points.append(
            {"version": item.version, "final_score": latest, "status": item.status}
        )
    return success({"submission_id": submission_id, "points": points})


@router.post("/{submission_id}/questions/generate")
async def generate_questions_endpoint(
    submission_id: str,
    user: User = Depends(require_roles("student", "teacher", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, submission_id)
    await require_submission_access(db, submission, user)
    if submission.status not in (
        state_machine.STATUS_ARTICLE_PASSED,
        state_machine.STATUS_COMPLETED,
    ):
        raise ForbiddenError("文章通过后才允许生成理解题")

    existing = (
        await db.execute(
            select(Question)
            .where(Question.submission_id == submission.id)
            .order_by(Question.order_index)
        )
    ).scalars().all()
    if existing:
        generated = existing
    else:
        content = decrypt_text(
            submission.content_enc,
            table="submissions",
            field="content",
            record_id=submission.id,
        )
        items = question_generator.generate_questions(content)
        generated = []
        for index, item in enumerate(items):
            qid = str(uuid.uuid4())
            question = Question(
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
            db.add(question)
            generated.append(question)
        await audit.append(
            db,
            actor=f"user:{user.id}",
            action="questions.generate",
            target=f"submission:{submission.id}",
            payload={"count": len(generated)},
        )
        await db.commit()

    return success(
        [
            {
                "id": q.id,
                "question_type": q.question_type,
                "stem": decrypt_text(
                    q.stem_enc, table="questions", field="stem", record_id=q.id
                ),
                "options": q.options,
                "order_index": q.order_index,
            }
            for q in generated
        ],
        "题目已生成",
    )


@router.get("/{submission_id}/evidence")
async def get_evidence(
    submission_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, submission_id)
    await require_submission_access(db, submission, user)
    pack = await _load_latest_pack(db, submission.id)
    if pack is None:
        raise NotFoundError("该提交暂无证据包")
    include_quotes = user.role in ("teacher", "admin")
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="evidence.view",
        target=f"submission:{submission_id}",
    )
    await db.commit()
    return success(evidence_pack.to_evidence_dict(pack, include_quotes=include_quotes))


@router.get("/{submission_id}/evidence/export")
async def export_evidence(
    submission_id: str,
    format: str = Query(default="json"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, submission_id)
    await require_submission_access(db, submission, user)
    pack = await _load_latest_pack(db, submission.id)
    if pack is None:
        raise NotFoundError("该提交暂无证据包")
    snapshot = evidence_pack.build_snapshot(pack, include_quotes=True)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="evidence.export",
        target=f"submission:{submission_id}",
        payload={"format": format},
    )
    await db.commit()
    if format == "md":
        return success({"format": "md", "markdown": _evidence_markdown(snapshot)})
    return success({"format": "json", "snapshot": snapshot})


@router.get("/{submission_id}/process")
async def get_process(
    submission_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, submission_id)
    await require_submission_access(db, submission, user)
    events = await process_trace.timeline(db, submission.id)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="process.view",
        target=f"submission:{submission_id}",
    )
    await db.commit()
    return success(
        {
            "submission_id": submission.id,
            "timeline": events,
            "summary": process_trace.summarize(events),
        }
    )
