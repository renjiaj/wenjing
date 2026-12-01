"""路由策略解析：优先级 assignment > course > global，并生成阈值快照。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import RoutingPolicy

DEFAULT_POLICY: dict = {
    "high_threshold": 60.0,
    "manual_low": 40.0,
    "manual_high": 75.0,
    "abstain_rules": {},
    "require_process_trace": False,
    "ai_log_required": False,
    "max_resubmit": 3,
    "max_answer_attempts": 3,
}

_POLICY_FIELDS = (
    "high_threshold",
    "manual_low",
    "manual_high",
    "abstain_rules",
    "require_process_trace",
    "ai_log_required",
    "max_resubmit",
    "max_answer_attempts",
)


async def _load(session: AsyncSession, scope: str, scope_id: str | None) -> dict | None:
    if scope_id is None:
        row = await session.scalar(
            select(RoutingPolicy).where(RoutingPolicy.scope == scope).limit(1)
        )
    else:
        row = await session.scalar(
            select(RoutingPolicy).where(
                RoutingPolicy.scope == scope, RoutingPolicy.scope_id == scope_id
            )
        )
    if row is None:
        return None
    return {field: getattr(row, field) for field in _POLICY_FIELDS}


async def resolve_policy(
    session: AsyncSession,
    *,
    course_id: str | None = None,
    assignment_id: str | None = None,
) -> dict:
    """按 global → course → assignment 顺序合并策略，返回 {thresholds, snapshot}。"""
    merged = dict(DEFAULT_POLICY)
    snapshot: dict[str, dict] = {}

    global_row = await _load(session, "GLOBAL", None)
    if global_row:
        snapshot["global"] = global_row
        merged.update(global_row)

    if course_id:
        course_row = await _load(session, "COURSE", course_id)
        if course_row:
            snapshot["course"] = course_row
            merged.update(course_row)

    if assignment_id:
        assignment_row = await _load(session, "ASSIGNMENT", assignment_id)
        if assignment_row:
            snapshot["assignment"] = assignment_row
            merged.update(assignment_row)

    return {"thresholds": merged, "snapshot": snapshot}


def routing_snapshot(thresholds: dict) -> dict:
    """构造 routing.route 所需的策略快照（已按优先级解析）。"""
    return {
        "global": {
            "high": thresholds["high_threshold"],
            "manual_low": thresholds["manual_low"],
            "manual_high": thresholds["manual_high"],
            "abstain_enabled": True,
        }
    }
