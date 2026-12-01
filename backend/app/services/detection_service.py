"""检测编排：统计 + LLM + 融合 + 多信号 + 路由，输出统一检测结果字典。"""


import time

from app.core.config import settings
from app.services.fusion import fuse
from app.services.llm_detector import safe_detect
from app.services.multi_signal import analyze_multi_signal
from app.services.policy import DEFAULT_POLICY, routing_snapshot
from app.services.routing import RoutingInput, route
from app.services.stats_detector import analyze_document

ENGINE_VERSIONS = {
    "stat": "stats_detector@1",
    "llm": "llm_detector@1",
    "fusion": "fusion@1",
    "routing": "routing@1",
    "prompt": "detect_article@1",
}



def _merge_paragraphs(meta_list: list[dict], llm_paragraphs: list[dict]) -> list[dict]:
    """合并统计段落元信息与 LLM 逐段判定（ai_probability/reason），供热力图与定位使用。"""
    mapping = {item.get("index"): item for item in (llm_paragraphs or [])}
    merged: list[dict] = []
    for meta in meta_list:
        item = dict(meta)
        extra = mapping.get(meta.get("index"))
        if extra:
            item["ai_probability"] = extra.get("ai_probability")
            item["reason"] = extra.get("reason")
        merged.append(item)
    return merged


async def run_detection(
    parsed: dict,
    *,
    policy: dict | None = None,
    use_mock: bool | None = None,
    history_submissions: list[dict] | None = None,
    peer_submissions: list[dict] | None = None,
    metadata: dict | None = None,
) -> dict:
    """执行一次完整检测，返回写库所需的检测结果字典。"""
    start = time.time()
    if use_mock is None:
        use_mock = settings.LLM_MOCK or not settings.LLM_BASE_URL
    if policy is None:
        policy = {"thresholds": dict(DEFAULT_POLICY), "snapshot": {}}
    thresholds = policy["thresholds"]

    stats = analyze_document(parsed)
    llm = await safe_detect(parsed["paragraphs"], use_mock=use_mock)
    fused = fuse(stats["stat_score"], llm.overall_ai_probability, degraded=llm.degraded)
    multi = analyze_multi_signal(
        parsed["text"],
        history_submissions=history_submissions,
        peer_submissions=peer_submissions,
        metadata=metadata,
    )

    routed = route(
        RoutingInput(
            final_score=fused.final_score,
            stat_score=fused.stat_score,
            llm_score=fused.llm_score,
            char_count=parsed["char_count"],
            degraded=fused.degraded,
            low_confidence=fused.low_confidence,
            mock=llm.mock,
            multi_signal_consistency=multi["multi_signal_consistency"],
            policy_snapshot=routing_snapshot(thresholds),
        )
    )

    suspicious = list(llm.suspicious_sentences)
    latency_ms = int((time.time() - start) * 1000)

    return {
        "stat_score": fused.stat_score,
        "llm_score": fused.llm_score,
        "final_score": fused.final_score,
        "risk_level": fused.risk_level,
        "confidence": routed.confidence,
        "route_tier": routed.route_tier,
        "abstain": routed.abstain,
        "abstain_reason": "；".join(routed.reasons) if routed.abstain else None,
        "features": stats["features"],
        "paragraphs": _merge_paragraphs(stats["paragraphs_meta"], llm.paragraphs),
        "suggestions": llm.suggestions,
        "degraded": llm.degraded,
        "mock": llm.mock,
        "suspicious_sentences": suspicious,
        "quote_texts": suspicious,
        "limitations": stats["limitations"],
        "similar_sources": multi["similarity_matches"],
        "metadata_anomalies": multi["metadata_anomalies"],
        "engine_versions": ENGINE_VERSIONS,
        "threshold_snapshot": policy["snapshot"],
        "latency_ms": latency_ms,

    }
