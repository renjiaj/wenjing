"""申诉接口：复用证据快照，快照不可变。"""

import json
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user, require_roles
from app.api.v1.permissions import get_submission, require_submission_access
from app.core.crypto import decrypt_text, encrypt_text
from app.core.errors import ForbiddenError, NotFoundError
from app.core.response import success
from app.db.session import get_db
from app.models.governance import Appeal, EvidencePack
from app.models.user import User
from app.services import audit, evidence_pack

router = APIRouter(prefix="/appeals", tags=["申诉"])


class AppealCreate(BaseModel):
    submission_id: str
    reason: str


@router.post("")
async def create_appeal(
    data: AppealCreate,
    user: User = Depends(require_roles("student", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    submission = await get_submission(db, data.submission_id)
    if submission.student_id != user.id and user.role != "admin":
        raise ForbiddenError("仅提交本人可发起申诉")

    pack = await db.scalar(
        select(EvidencePack)
        .where(EvidencePack.submission_id == submission.id)
        .order_by(EvidencePack.created_at.desc())
        .limit(1)
    )
    if pack is not None:
        snapshot = evidence_pack.build_snapshot(pack, include_quotes=True)
    else:
        snapshot = {"submission_id": submission.id, "snapshot_immutable": True, "note": "无证据包"}

    appeal_id = str(uuid.uuid4())
    appeal = Appeal(
        id=appeal_id,
        submission_id=submission.id,
        student_id=user.id,
        reason_enc=encrypt_text(
            data.reason, table="appeals", field="reason", record_id=appeal_id
        ),
        status="OPEN",
        evidence_snapshot_enc=encrypt_text(
            json.dumps(snapshot, ensure_ascii=False),
            table="appeals",
            field="evidence_snapshot",
            record_id=appeal_id,
        ),
    )
    db.add(appeal)
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="appeal.create",
        target=f"appeal:{appeal_id}",
        payload={"submission_id": submission.id},
    )
    await db.commit()
    return success({"appeal_id": appeal.id, "status": appeal.status}, "申诉已提交")


@router.get("/{appeal_id}/evidence")
async def get_appeal_evidence(
    appeal_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    appeal = await db.get(Appeal, appeal_id)
    if appeal is None:
        raise NotFoundError("申诉不存在")
    submission = await get_submission(db, appeal.submission_id)
    await require_submission_access(db, submission, user)

    snapshot = json.loads(
        decrypt_text(
            appeal.evidence_snapshot_enc,
            table="appeals",
            field="evidence_snapshot",
            record_id=appeal.id,
        )
    )
    await audit.append(
        db,
        actor=f"user:{user.id}",
        action="appeal.evidence.view",
        target=f"appeal:{appeal.id}",
    )
    await db.commit()
    return success(
        {
            "appeal_id": appeal.id,
            "status": appeal.status,
            "snapshot": snapshot,
            "immutable": True,
        }
    )
