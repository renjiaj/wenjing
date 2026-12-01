"""阈值校准：只读建议，不自动修改阈值。

管理员确认后才可写入 routing_policies，且写入需写审计。本模块仅生成建议。
"""


def threshold_calibration_suggestions(
    *,
    total: int,
    rejected: int,
    manual: int,
    current_high_threshold: float,
) -> dict:
    """生成"阈值校准建议"只读报告。"""
    suggestions: list[str] = []
    reject_rate = rejected / total if total else 0.0
    manual_rate = manual / total if total else 0.0

    if reject_rate > 0.4:
        suggestions.append("打回率偏高，建议上调 high_threshold 或增加人工抽检。")
    elif reject_rate < 0.05 and total >= 20:
        suggestions.append("打回率偏低，建议复核 high_threshold 是否过于宽松。")
    if manual_rate > 0.3:
        suggestions.append("人工复核比例偏高，建议检查特征权重与置信度门槛。")
    if not suggestions:
        suggestions.append("当前阈值分布基本稳定，暂不建议调整。")

    return {
        "current_high_threshold": current_high_threshold,
        "reject_rate": round(reject_rate, 4),
        "manual_rate": round(manual_rate, 4),
        "suggestions": suggestions,
        "applied": False,
        "note": "只读建议，不自动修改阈值；需管理员确认后写入 routing_policies 并写审计。",
    }
