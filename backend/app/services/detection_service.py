"""检测编排：统计 + LLM + 融合 + 多信号 + 路由；支持 ModelArts remote 模式。

默认 DETECTOR_MODE=local，行为与之前完全一致、可回退。
remote 模式调用 MODELARTS_ENDPOINT/predict；超时或失败降级回 local，
且降级结果强制 route_tier=INSUFFICIENT_EVIDENCE（不得进入高置信可疑）。
"""

import time

import httpx

from app.core.config import settings
from app.services.fusion import fuse
from app.services.llm_detector import safe_detect
from app.services.multi_signal import analyze_multi_signal
from app.services.policy import DEFAULT_POLICY, routing_snapshot
from app.services.routing import RoutingInput, route
from app.services.stats_detector import LIMITATIONS, analyze_document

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


async def _remote_predict(text: str) -> dict | None:
    """调用 ModelArts 内网推理服务；失败/超时返回 None（由调用方降级）。"""
    endpoint = settings.MODELARTS_ENDPOINT.rstrip("/")
    if not endpoint:
        return None
    try:
        async with httpx.AsyncClient(timeout=settings.MODELARTS_TIMEOUT) as client:
            resp = await client.post(f"{endpoint}/predict", json={"text": text})
            resp.raise_for_status()
            return resp.json()
    except Exception:  # noqa: BLE001 - 网络/解析失败均降级
        return None


def _remote_result(remote: dict, policy: dict) -> dict:
    degraded = bool(remote.get("degraded"))
    route_tier = remote.get("route_tier") or "INSUFFICIENT_EVIDENCE"
    abstain = bool(remote.get("abstain"))
    # 安全兜底：远程降级不得进入高置信
    if degraded and route_tier == "HIGH_CONFIDENCE_SUSPICIOUS":
        route_tier = "INSUFFICIENT_EVIDENCE"
        abstain = True
    return {
        "stat_score": float(remote.get("stat_score", 0.0)),
        "llm_score": float(remote.get("llm_score", 0.0)),
        "final_score": float(remote.get("final_score", 0.0)),
        "risk_level": remote.get("risk_level", "low"),
        "confidence": float(remote.get("confidence", 0.0)),
        "route_tier": route_tier,
        "abstain": abstain,
        "abstain_reason": "远程降级，平台弃权" if degraded and abstain else None,
        "features": remote.get("features") or [],
        "paragraphs": remote.get("paragraphs") or [],
        "suggestions": [],
        "degraded": degraded,
        "mock": bool(remote.get("mock", False)),
        "suspicious_sentences": [],
        "quote_texts": [],
        "limitations": LIMITATIONS,
        "similar_sources": [],
        "metadata_anomalies": [],
        "engine_versions": {**ENGINE_VERSIONS, "remote": "modelarts-inference@1"},
        "threshold_snapshot": policy["snapshot"],
        "latency_ms": int(remote.get("latency_ms", 0)),
    }


async def run_detection(
    parsed: dict,
    *,
    policy: dict | None = None,
    use_mock: bool | None = None,
    history_submissions: list[dict] | None = None,
    peer_submissions: list[dict] | None = None,
    metadata: dict | None = None,
) -> dict:
    """执行一次完整检测；remote 优先，失败降级回本地，默认 local 行为不变。"""
    start = time.time()
    if use_mock is None:
        use_mock = settings.LLM_MOCK or not settings.LLM_BASE_URL
    if policy is None:
        policy = {"thresholds": dict(DEFAULT_POLICY), "snapshot": {}}
    thresholds = policy["thresholds"]

    fallback_from_remote = False
    if settings.DETECTOR_MODE == "remote" and settings.MODELARTS_ENDPOINT:
        remote = await _remote_predict(parsed["text"])
        if remote is not None:
            return _remote_result(remote, policy)
        fallback_from_remote = True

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

    result = {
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

    if fallback_from_remote:
        result["degraded"] = True
        result["route_tier"] = "INSUFFICIENT_EVIDENCE"
        result["abstain"] = True
        result["abstain_reason"] = "远程推理不可用，已降级回本地；证据不足，平台弃权"
    return result
