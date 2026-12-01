"""过程留痕服务：事件、AI 使用日志、过程工件。"""

import hashlib
import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_text
from app.models.process import AIUsageLog, ProcessArtifact, ProcessEvent

VALID_EVENT_TYPES = {
    "UPLOAD",
    "EDIT",
    "SUBMIT",
    "AI_QUERY",
    "AI_RESPONSE",
    "REFLECTION",
    "DISCUSSION",
    "NOTE",
}
VALID_ARTIFACT_TYPES = {"ITERATION", "AI_LOG", "REFLECTION", "DISCUSSION", "NOTE"}


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


async def append_event(
    session: AsyncSession,
    *,
    submission_id: str,
    student_id: str,
    event_type: str,
    payload: str | dict,
    client_meta: dict | None = None,
) -> ProcessEvent:
    """追加过程事件（payload 加密入库，仅存哈希用于校验）。"""
    event_id = str(uuid.uuid4())
    payload_text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    event = ProcessEvent(
        id=event_id,
        submission_id=submission_id,
        student_id=student_id,
        event_type=event_type,
        occurred_at=_now(),
        payload_enc=encrypt_text(
            payload_text, table="process_events", field="payload", record_id=event_id
        ),
        payload_sha256=_sha256(payload_text),
        client_meta=client_meta or {},
    )
    session.add(event)
    await session.flush()
    return event


async def add_ai_log(
    session: AsyncSession,
    *,
    submission_id: str,
    student_id: str,
    prompt: str,
    response: str,
    verification: str | None = None,
    tool_name: str | None = None,
) -> AIUsageLog:
    log_id = str(uuid.uuid4())
    log = AIUsageLog(
        id=log_id,
        submission_id=submission_id,
        student_id=student_id,
        prompt_enc=encrypt_text(prompt, table="ai_usage_logs", field="prompt", record_id=log_id),
        response_enc=encrypt_text(
            response, table="ai_usage_logs", field="response", record_id=log_id
        ),
        verification_enc=(
            encrypt_text(
                verification, table="ai_usage_logs", field="verification", record_id=log_id
            )
            if verification
            else None
        ),
        tool_name=tool_name,
        occurred_at=_now(),
    )
    session.add(log)
    await session.flush()
    return log


async def add_artifact(
    session: AsyncSession,
    *,
    submission_id: str,
    artifact_type: str,
    filename: str | None,
    content: str,
) -> ProcessArtifact:
    artifact_id = str(uuid.uuid4())
    artifact = ProcessArtifact(
        id=artifact_id,
        submission_id=submission_id,
        artifact_type=artifact_type,
        filename=filename,
        content_enc=encrypt_text(
            content, table="process_artifacts", field="content", record_id=artifact_id
        ),
        sha256=_sha256(content),
    )
    session.add(artifact)
    await session.flush()
    return artifact


async def timeline(session: AsyncSession, submission_id: str) -> list[dict]:
    """返回脱敏时间线（不含事件正文，只含类型、时间、摘要哈希）。"""
    rows = (
        await session.execute(
            select(ProcessEvent)
            .where(ProcessEvent.submission_id == submission_id)
            .order_by(ProcessEvent.occurred_at)
        )
    ).scalars().all()
    return [
        {
            "event_type": row.event_type,
            "occurred_at": row.occurred_at.isoformat() if row.occurred_at else None,
            "payload_sha256": row.payload_sha256,
            "client_meta": row.client_meta,
        }
        for row in rows
    ]


def summarize(events: list[dict]) -> dict:
    counts: dict[str, int] = {}
    for event in events:
        counts[event["event_type"]] = counts.get(event["event_type"], 0) + 1
    return {"total": len(events), "by_type": counts}
