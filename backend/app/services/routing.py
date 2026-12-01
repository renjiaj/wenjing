"""三档复核路由与弃权规则（纯函数）。

路由等级：
- HIGH_CONFIDENCE_SUSPICIOUS：高置信可疑，进入教师快速复核队列，不得自动处分；
- NEEDS_MANUAL_REVIEW：需人工复核，强制进入教师人工队列；
- INSUFFICIENT_EVIDENCE：证据不足，平台明确弃权，不打扰教师，不输出确定结论；
- LOW_RISK_PASS：仅内部统计态低风险通过，不得包装成"确定非 AI"。

阈值常量集中在文件顶部；策略快照按 assignment > course > global 优先级覆盖。
Mock 模式或降级检测绝不进入 HIGH_CONFIDENCE_SUSPICIOUS。
"""

from pydantic import BaseModel, Field

from app.core.config import settings

ROUTE_HIGH = "HIGH_CONFIDENCE_SUSPICIOUS"
ROUTE_MANUAL = "NEEDS_MANUAL_REVIEW"
ROUTE_INSUFFICIENT = "INSUFFICIENT_EVIDENCE"
ROUTE_LOW_PASS = "LOW_RISK_PASS"

# 默认阈值（可被策略快照覆盖；后者优先级：assignment > course > global）
DEFAULT_THRESHOLDS: dict = {
    "high": settings.ROUTING_HIGH_THRESHOLD,
    "manual_low": settings.ROUTING_MANUAL_LOW,
    "manual_high": settings.ROUTING_MANUAL_HIGH,
    "abstain_enabled": settings.ROUTING_ABSTAIN_ENABLED,
}

SCOPE_PRIORITY = ("global", "course", "assignment")

MIN_CHAR_COUNT = 200
FEATURE_CONFLICT_HIGH = 0.7
CONSISTENCY_LOW = 0.3


class RoutingInput(BaseModel):
    """路由输入。"""

    final_score: float
    stat_score: float
    llm_score: float
    char_count: int
    degraded: bool = False
    low_confidence: bool = False
    mock: bool = False
    missing_features: bool = False
    feature_conflict: float = 0.0
    multi_signal_consistency: float = 1.0
    policy_snapshot: dict = Field(default_factory=dict)


class RoutingResult(BaseModel):
    """路由输出。"""

    route_tier: str
    abstain: bool
    notify_teacher: bool
    confidence: float
    auto_punish: bool = False
    reasons: list[str]


def resolve_thresholds(policy_snapshot: dict | None = None) -> dict:
    """按 global → course → assignment 顺序合并阈值（后者覆盖前者）。"""
    merged = dict(DEFAULT_THRESHOLDS)
    if policy_snapshot:
        for scope in SCOPE_PRIORITY:
            overrides = policy_snapshot.get(scope) or {}
            merged.update(overrides)
    return merged


def _confidence(feature_conflict: float, consistency: float) -> float:
    value = consistency * (1.0 - feature_conflict)
    return round(max(0.0, min(1.0, value)), 2)


def route(inp: RoutingInput) -> RoutingResult:
    """根据多信号与阈值计算路由等级。"""
    thresholds = resolve_thresholds(inp.policy_snapshot)
    confidence = _confidence(inp.feature_conflict, inp.multi_signal_consistency)

    def insufficient(reason: str) -> RoutingResult:
        return RoutingResult(
            route_tier=ROUTE_INSUFFICIENT,
            abstain=True,
            notify_teacher=False,
            confidence=confidence,
            auto_punish=False,
            reasons=[reason],
        )

    # 1) 降级 / Mock：绝不进入高置信，平台弃权
    if inp.degraded or inp.mock:
        return insufficient("降级/Mock 检测，证据不足，平台弃权，不打扰教师")

    # 2) 样本不足
    if inp.char_count < MIN_CHAR_COUNT:
        return insufficient("中文字符少于 200，样本不足，平台弃权")

    # 3) 关键特征缺失
    if inp.missing_features:
        return insufficient("关键特征缺失，证据不足，平台弃权")

    # 4) 低置信：按第4条规则归入证据不足并弃权
    if thresholds.get("abstain_enabled", True) and inp.low_confidence:
        return insufficient("多信号置信度不足（低置信），平台弃权")

    # 5) 统计与 LLM 严重冲突且无第二信号支持
    if (
        inp.feature_conflict >= FEATURE_CONFLICT_HIGH
        and inp.multi_signal_consistency <= CONSISTENCY_LOW
        and inp.final_score >= thresholds["manual_high"]
    ):
        return insufficient("统计与 LLM 严重冲突且无第二信号支持，平台弃权")

    # 6) 高置信可疑：仅进入教师快速复核，不自动处分
    if inp.final_score >= thresholds["high"]:
        return RoutingResult(
            route_tier=ROUTE_HIGH,
            abstain=False,
            notify_teacher=True,
            confidence=confidence,
            auto_punish=False,
            reasons=["高置信可疑，仅进入教师快速复核队列，不得自动处分"],
        )

    # 7) 需人工复核
    if inp.final_score >= thresholds["manual_low"]:
        return RoutingResult(
            route_tier=ROUTE_MANUAL,
            abstain=False,
            notify_teacher=True,
            confidence=confidence,
            auto_punish=False,
            reasons=["需人工复核，强制进入教师人工队列"],
        )

    # 8) 内部统计态低风险通过（不等于"确定非 AI"）
    return RoutingResult(
        route_tier=ROUTE_LOW_PASS,
        abstain=False,
        notify_teacher=False,
        confidence=confidence,
        auto_punish=False,
        reasons=["内部统计态低风险通过，不表示确定非 AI"],
    )
