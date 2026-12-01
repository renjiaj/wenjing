"""集中管理提交状态迁移。

状态迁移逻辑不得写在路由里；非法迁移返回 409 并说明当前状态与允许动作。
三档路由是复核路由，不等同于处分状态；本模块不自动裁决学术不端。
"""

from app.core.errors import AppException, ErrorCode

STATUS_SUBMITTED = "SUBMITTED"
STATUS_ARTICLE_REJECTED = "ARTICLE_REJECTED"
STATUS_ARTICLE_PASSED = "ARTICLE_PASSED"
STATUS_COMPLETED = "COMPLETED"
STATUS_MANUAL_REVIEW = "MANUAL_REVIEW"

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    STATUS_SUBMITTED: {
        STATUS_ARTICLE_PASSED,
        STATUS_ARTICLE_REJECTED,
        STATUS_MANUAL_REVIEW,
    },
    STATUS_ARTICLE_REJECTED: {STATUS_MANUAL_REVIEW},
    STATUS_ARTICLE_PASSED: {STATUS_COMPLETED, STATUS_MANUAL_REVIEW},
    STATUS_COMPLETED: set(),
    STATUS_MANUAL_REVIEW: set(),
}


def allowed_actions(current: str) -> list[str]:
    """返回当前状态允许迁移到的目标状态列表。"""
    return sorted(ALLOWED_TRANSITIONS.get(current, set()))


def assert_transition(current: str, target: str) -> None:
    """校验迁移合法性；非法迁移抛出 409。"""
    if target not in ALLOWED_TRANSITIONS.get(current, set()):
        raise AppException(
            f"非法状态迁移：{current} -> {target}；当前状态 {current} 允许动作："
            f"{allowed_actions(current)}",
            ErrorCode.STATE_INVALID,
            409,
        )


def transition(submission, target: str) -> None:
    """执行状态迁移（先校验后赋值）。"""
    assert_transition(submission.status, target)
    submission.status = target
