"""文镜远程推理服务（ModelArts 自定义镜像入口）。

POST /predict {text} → 复用后端 stats_detector / fusion / routing（及可选的 LLM）纯逻辑。
无 LLM 配置时自动 Mock 降级（degraded=true），路由弃权，绝不包装成高置信。
"""

import time

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.fusion import fuse
from app.services.llm_detector import safe_detect
from app.services.parser import parse_text
from app.services.routing import RoutingInput, route
from app.services.stats_detector import analyze_document

app = FastAPI(title="文镜推理服务", version="0.1.0")


class PredictRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200000)


def _merge_paragraphs(meta_list: list[dict], llm_paragraphs: list[dict]) -> list[dict]:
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


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok", "service": "wenjing-inference", "version": "0.1.0"}


@app.post("/predict")
async def predict(payload: PredictRequest) -> dict:
    start = time.perf_counter()
    parsed = parse_text(payload.text)
    stats = analyze_document(parsed)

    use_mock = settings.LLM_MOCK or not settings.LLM_BASE_URL
    llm = await safe_detect(parsed["paragraphs"], use_mock=use_mock)

    fused = fuse(stats["stat_score"], llm.overall_ai_probability, degraded=llm.degraded)
    routed = route(
        RoutingInput(
            final_score=fused.final_score,
            stat_score=fused.stat_score,
            llm_score=fused.llm_score,
            char_count=parsed["char_count"],
            degraded=fused.degraded,
            low_confidence=fused.low_confidence,
            mock=llm.mock,
        )
    )

    return {
        "final_score": fused.final_score,
        "risk_level": fused.risk_level,
        "route_tier": routed.route_tier,
        "confidence": routed.confidence,
        "abstain": routed.abstain,
        "features": stats["features"],
        "paragraphs": _merge_paragraphs(stats["paragraphs_meta"], llm.paragraphs),
        "degraded": fused.degraded,
        # 供后端 remote 模式复用的附加字段
        "stat_score": fused.stat_score,
        "llm_score": fused.llm_score,
        "mock": llm.mock,
        "latency_ms": int((time.perf_counter() - start) * 1000),
    }