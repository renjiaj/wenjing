"""过程留痕接口：事件、AI 使用日志、过程工件（学生本人；提交类限流）。"""

import time

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_roles
from app.api.v1.permissions import get_submission
from app.core.errors import AppException, ErrorCode, ForbiddenError
from app.core.response import success
from app.db.session import get_db
from app.models.user import User
from app.services import audit, process_trace

router = APIRouter(tags=["过程留痕"])

_RATE_LIMIT: dict[str, list[float]] = {}
_RATE_WINDOW_SECONDS = 60
_RATE_MAX_EVENTS = 30


class ProcessEventCreate(BaseModel):
    submission_id: str
    event_type: str
    payload: str
    client_meta: dict | None = None


class AIUsageLogCreate(BaseModel):
    submission_id: str
    prompt: str
    response: str
    verification: str | None = None
    tool_name: str | None = None


class ArtifactCreate(BaseModel):
    submission_id: str
    artifact_type: str
    filename: str | None = None
    content: str


def _check_rate(student_id: str) -> None:
    now = time.time()
    bucket = [t for t in _RATE_LIMIT.get(student_id, []) if now - t < _RATE_WINDOW_SECONDS]
    if len(bucket) >= _RATE_MAX_EVENTS:
        raise AppException("提交过于频繁，请稍后再试", ErrorCode.BAD_REQUEST, 429)
    bucket.append(now)
    _RATE_LIMIT[student_id] = bucket


async def _own_submission(db: AsyncSession, submission_id: str, user: User):
    submission = await get_submission(db, submission_id)
    if submission.student_id != user.id and user.role != "admin":
        raise ForbiddenError("仅提交本人可写入过程留痕")
    return submission


@router.post("/process/events")
async def create_process_event(
    data: ProcessEventCreate,
    user: User = Depends(require_roles("student", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if data.event_type not in process_trace.VALID_EVENT_TYPES:
        raise AppException(
            f"非法事件类型：{data.event_type}", ErrorCode.BAD_REQUEST, 400
        )
    if len(data.payload) > 5000:
        raise AppException("事件内容长度不能超过 5000 字", ErrorCode.BAD_REQUEST, 400)
    submission = await _own_submission(db, data.submission_id, user)
    _check_rate(user.id)
    event = await process_trace.append_event(
        db,
        submission_id=submission.id,
        student_id=user.id,
        event_type=data.event_type,
        payload=data.payload,
        client_meta=data.client_meta,
    )
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="process.event.create",
        target=f"submission:{submission.id}",
        payload={"event_type": data.event_type},
    )
    await db.commit()
    return success({"event_id": event.id, "event_type": event.event_type}, "已记录")


@router.post("/ai-usage-logs")
async def create_ai_usage_log(
    data: AIUsageLogCreate,
    user: User = Depends(require_roles("student", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await _own_submission(db, data.submission_id, user)
    _check_rate(user.id)
    log = await process_trace.add_ai_log(
        db,
        submission_id=submission.id,
        student_id=user.id,
        prompt=data.prompt,
        response=data.response,
        verification=data.verification,
        tool_name=data.tool_name,
    )
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="ai_usage.create",
        target=f"submission:{submission.id}",
    )
    await db.commit()
    return success({"log_id": log.id}, "已记录 AI 使用日志")


@router.post("/process/artifacts")
async def create_artifact(
    data: ArtifactCreate,
    user: User = Depends(require_roles("student", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if data.artifact_type not in process_trace.VALID_ARTIFACT_TYPES:
        raise AppException(
            f"非法工件类型：{data.artifact_type}", ErrorCode.BAD_REQUEST, 400
        )
    submission = await _own_submission(db, data.submission_id, user)
    _check_rate(user.id)
    artifact = await process_trace.add_artifact(
        db,
        submission_id=submission.id,
        artifact_type=data.artifact_type,
        filename=data.filename,
        content=data.content,
    )
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="process.artifact.create",
        target=f"submission:{submission.id}",
        payload={"artifact_type": data.artifact_type},
    )
    await db.commit()
    return success({"artifact_id": artifact.id}, "工件已上传")
