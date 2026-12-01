"""融合评分测试：权重公式边界、降级、风险分级、低置信。"""

from app.services.fusion import (
    LLM_WEIGHT,
    STAT_WEIGHT,
    fuse,
)


def test_weight_formula() -> None:
    """final = 0.35*stat + 0.65*llm*100。"""
    result = fuse(50, 0.8)
    expected = STAT_WEIGHT * 50 + LLM_WEIGHT * 80
    assert result.final_score == round(expected, 2)
    assert result.stat_score == 50
    assert result.llm_score == 80
    assert result.degraded is False


def test_boundaries_zero_and_full() -> None:
    """0 与 100 边界。"""
    assert fuse(0, 0.0).final_score == 0.0
    assert fuse(100, 1.0).final_score == 100.0


def test_degraded_uses_stat_score() -> None:
    """LLM 不可用应以统计分为最终分并置 degraded。"""
    result = fuse(70, 0.0, degraded=True)
    assert result.final_score == 70
    assert result.degraded is True


def test_risk_levels() -> None:
    """风险分级 30/60 边界。"""
    assert fuse(0, 0.0).risk_level == "low"
    assert fuse(40, 0.4).risk_level == "medium"
    assert fuse(80, 0.9).risk_level == "high"


def test_low_confidence_gap() -> None:
    """统计与 LLM 分差 >35 标记低置信。"""
    assert fuse(20, 0.9).low_confidence is True  # 分差 70


def test_low_confidence_probability() -> None:
    """llm_prob<0.55 标记低置信。"""
    assert fuse(50, 0.3).low_confidence is True


def test_high_confidence_consistent() -> None:
    """分差小且概率高不标记低置信。"""
    assert fuse(60, 0.6).low_confidence is False
