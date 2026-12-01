"""三档路由与弃权测试。"""

from app.services.routing import (
    ROUTE_HIGH,
    ROUTE_INSUFFICIENT,
    ROUTE_LOW_PASS,
    ROUTE_MANUAL,
    RoutingInput,
    route,
)


def _base(**overrides) -> RoutingInput:
    data = dict(final_score=80, stat_score=80, llm_score=80, char_count=1000)
    data.update(overrides)
    return RoutingInput(**data)


def test_high_confidence_suspicious_not_auto_punish() -> None:
    """高置信可疑：进入教师快速复核，不自动处分。"""
    result = route(_base())
    assert result.route_tier == ROUTE_HIGH
    assert result.abstain is False
    assert result.notify_teacher is True
    assert result.auto_punish is False


def test_manual_band_transfers_to_review() -> None:
    """中等分数段转人工复核。"""
    result = route(_base(final_score=55, stat_score=55, llm_score=55))
    assert result.route_tier == ROUTE_MANUAL
    assert result.notify_teacher is True


def test_low_risk_pass() -> None:
    """低分内部统计态通过，不打扰教师。"""
    result = route(_base(final_score=10, stat_score=10, llm_score=10))
    assert result.route_tier == ROUTE_LOW_PASS
    assert result.notify_teacher is False


def test_insufficient_short_text_abstains() -> None:
    """样本不足：弃权且不打扰教师。"""
    result = route(_base(char_count=100))
    assert result.route_tier == ROUTE_INSUFFICIENT
    assert result.abstain is True
    assert result.notify_teacher is False


def test_degraded_never_high() -> None:
    """降级检测绝不进入高置信。"""
    result = route(_base(degraded=True))
    assert result.route_tier == ROUTE_INSUFFICIENT


def test_mock_never_high() -> None:
    """Mock 检测绝不进入高置信。"""
    result = route(_base(mock=True))
    assert result.route_tier != ROUTE_HIGH
    assert result.route_tier == ROUTE_INSUFFICIENT


def test_low_confidence_abstains() -> None:
    """低置信按规则归入证据不足并弃权。"""
    result = route(_base(low_confidence=True))
    assert result.route_tier == ROUTE_INSUFFICIENT
    assert result.abstain is True


def test_conflict_without_second_signal_abstains() -> None:
    """统计与 LLM 严重冲突且无第二信号支持时弃权。"""
    result = route(_base(feature_conflict=0.85, multi_signal_consistency=0.1))
    assert result.route_tier == ROUTE_INSUFFICIENT


def test_missing_features_abstains() -> None:
    """关键特征缺失时弃权。"""
    result = route(_base(missing_features=True))
    assert result.route_tier == ROUTE_INSUFFICIENT


def test_policy_priority_assignment_over_global() -> None:
    """策略阈值优先级：assignment > course > global。"""
    snapshot = {
        "global": {"high": 90},
        "course": {"high": 85},
        "assignment": {"high": 95},
    }
    result = route(_base(final_score=90, policy_snapshot=snapshot))
    assert result.route_tier == ROUTE_MANUAL  # 90 < assignment 95


def test_policy_global_threshold_used() -> None:
    """仅 global 时以其阈值判断。"""
    result = route(_base(final_score=90, policy_snapshot={"global": {"high": 90}}))
    assert result.route_tier == ROUTE_HIGH
