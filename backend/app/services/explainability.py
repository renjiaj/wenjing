"""可解释报告：面向教务/申诉委员会，含结论、证据强度、局限、版本、阈值、弃权原因。"""


def build_report(
    *,
    submission_id: str,
    status: str,
    detection: dict,
    evidence: dict,
    format: str = "json",
) -> dict | str:
    """基于已存储的检测与证据生成可解释报告，不重新计算。"""
    route_tier = detection.get("route_tier") or evidence.get("route_tier")
    abstain = bool(detection.get("abstain") or evidence.get("abstain"))
    confidence = detection.get("confidence", evidence.get("confidence", 0.0))

    report = {
        "submission_id": submission_id,
        "status": status,
        "conclusion": f"复核路由：{route_tier}；本报告仅作复核线索，不构成学术不端结论。",
        "route_tier": route_tier,
        "evidence_strength": round(float(confidence or 0.0), 2),
        "abstain": abstain,
        "abstain_reason": evidence.get("abstain_reason"),
        "limitations": evidence.get("limitations") or [],
        "engine_versions": evidence.get("engine_versions") or {},
        "threshold_snapshot": evidence.get("threshold_snapshot") or {},
        "degraded": detection.get("degraded", False),
        "created_at": evidence.get("created_at"),
        "disclaimer": "本报告不自动裁决学术不端，不替代师生沟通，不直接用于惩罚。",
    }
    if format == "md":
        return _to_markdown(report)
    return report


def _to_markdown(report: dict) -> str:
    limitations = "\n".join(f"- {item}" for item in report["limitations"]) or "- 无"
    versions = "\n".join(f"- {k}: {v}" for k, v in report["engine_versions"].items()) or "- 无"
    thresholds = (
        "\n".join(f"- {k}: {v}" for k, v in report["threshold_snapshot"].items()) or "- 无"
    )
    return (
        f"# 可解释报告：{report['submission_id']}\n\n"
        f"**结论**：{report['conclusion']}\n\n"
        f"- 复核路由：{report['route_tier']}\n"
        f"- 证据强度（置信度）：{report['evidence_strength']}\n"
        f"- 是否弃权：{report['abstain']}\n"
        f"- 弃权原因：{report.get('abstain_reason') or '无'}\n"
        f"- 是否降级：{report['degraded']}\n"
        f"- 生成时间依据：{report['created_at']}\n\n"
        f"## 局限\n{limitations}\n\n"
        f"## 模型/引擎版本\n{versions}\n\n"
        f"## 阈值快照\n{thresholds}\n\n"
        f"> {report['disclaimer']}\n"
    )
