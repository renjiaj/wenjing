"""管理端补充接口：用户管理、审计日志列表、校准建议。"""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_roles
from app.core.errors import NotFoundError
from app.core.response import success
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.submission import Submission
from app.models.user import User
from app.services import audit, calibration

router = APIRouter(prefix="/admin", tags=["管理"])


class UserStatusUpdate(BaseModel):
    is_active: bool


@router.get("/users")
async def list_users(
    _: object = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (await db.execute(select(User).order_by(User.created_at.desc()))).scalars().all()
    return success(
        [
            {
                "id": item.id,
                "username": item.username,
                "role": item.role,
                "display_name": item.display_name,
                "email": item.email,
                "is_active": item.is_active,
                "must_change_password": item.must_change_password,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in rows
        ]
    )


@router.put("/users/{user_id}/status")
async def set_user_status(
    user_id: str,
    data: UserStatusUpdate,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    target = await db.get(User, user_id)
    if target is None:
        raise NotFoundError("用户不存在")
    target.is_active = data.is_active
    await audit.append(
        db,
        actor=f"user:{admin.id}",
        action="user.status.update",
        target=f"user:{user_id}",
        payload={"is_active": data.is_active},
    )
    await db.commit()
    return success({"id": user_id, "is_active": data.is_active}, "已更新用户状态")


@router.get("/audit/logs")
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _: object = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))
    ).scalars().all()
    return success(
        [
            {
                "id": item.id,
                "actor": item.actor,
                "action": item.action,
                "target": item.target,
                "payload_sha256": item.payload_sha256,
                "curr_hash": item.curr_hash,
                "timestamp": item.timestamp,
            }
            for item in rows
        ]
    )


@router.get("/calibration")
async def calibration_report(
    _: object = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    total = await db.scalar(select(func.count()).select_from(Submission)) or 0
    rejected = (
        await db.scalar(
            select(func.count())
            .select_from(Submission)
            .where(Submission.status == "ARTICLE_REJECTED")
        )
    ) or 0
    manual = (
        await db.scalar(
            select(func.count())
            .select_from(Submission)
            .where(Submission.status == "MANUAL_REVIEW")
        )
    ) or 0
    result = calibration.threshold_calibration_suggestions(
        total=int(total),
        rejected=int(rejected),
        manual=int(manual),
        current_high_threshold=60.0,
    )
    return success(result)
