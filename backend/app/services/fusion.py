"""融合评分与置信度（纯逻辑）。

final = 0.35 * stat_score + 0.65 * llm_prob * 100
- 风险分级：>=60 高、>=30 中、其余低；
- LLM 不可用（degraded）→ final = stat_score、degraded=true；
- 统计分与 LLM 分差 >35 或 llm_prob<0.55 → low_confidence=true。

本模块不做任何裁决，final_score 仅为复核线索。
"""

from pydantic import BaseModel

STAT_WEIGHT = 0.35
LLM_WEIGHT = 0.65

RISK_LOW_THRESHOLD = 30.0
RISK_HIGH_THRESHOLD = 60.0

LOW_CONFIDENCE_GAP = 35.0
LOW_LLM_PROBABILITY = 0.55


class FusionResult(BaseModel):
    """融合结果。"""

    final_score: float
    stat_score: float
    llm_score: float
    risk_level: str
    degraded: bool
    low_confidence: bool
    reasons: list[str]


def _risk_level(score: float) -> str:
    if score >= RISK_HIGH_THRESHOLD:
        return "high"
    if score >= RISK_LOW_THRESHOLD:
        return "medium"
    return "low"


def fuse(
    stat_score: float, llm_probability: float, *, degraded: bool = False
) -> FusionResult:
    """融合统计分与 LLM 概率。degraded=True 时以统计分为最终分。"""
    stat = max(0.0, min(100.0, stat_score))
    reasons: list[str] = []

    if degraded:
        final = stat
        llm_score = 0.0
        low_confidence = True
        reasons.append("LLM 不可用，采用统计分作为最终分（降级检测）")
    else:
        prob = max(0.0, min(1.0, llm_probability))
        llm_score = prob * 100.0
        final = STAT_WEIGHT * stat + LLM_WEIGHT * llm_score
        low_confidence = abs(stat - llm_score) > LOW_CONFIDENCE_GAP or (
            prob < LOW_LLM_PROBABILITY
        )
        if abs(stat - llm_score) > LOW_CONFIDENCE_GAP:
            reasons.append("统计分与 LLM 分差超过 35，置信度偏低")
        if prob < LOW_LLM_PROBABILITY:
            reasons.append("LLM 概率低于 0.55，置信度偏低")

    final = round(max(0.0, min(100.0, final)), 2)
    return FusionResult(
        final_score=final,
        stat_score=round(stat, 2),
        llm_score=round(llm_score, 2),
        risk_level=_risk_level(final),
        degraded=degraded,
        low_confidence=low_confidence,
        reasons=reasons,
    )
