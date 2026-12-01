"""证据包构建与读取（片段级定位 + 特征归因 + 加密引文）。

quote_enc 必须 AES-256-GCM 加密；AAD 复用第2条规则（表名:字段名:记录ID）。
"""

import hashlib
import json
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_text, encrypt_text
from app.models.governance import EvidencePack


def _mask_quotes(quotes: list[str]) -> list[dict]:
    """对可疑句子做脱敏：只保留哈希与长度，不外泄原文。"""
    return [
        {
            "hash": hashlib.sha256(q.encode("utf-8")).hexdigest()[:12],
            "length": len(q),
        }
        for q in quotes
    ]


async def build_and_store(
    session: AsyncSession,
    *,
    submission_id: str,
    detection_id: str,
    result: dict,
) -> EvidencePack:
    """根据检测结果构建并落库证据包（含加密引文）。"""
    pack_id = str(uuid.uuid4())
    quotes = result.get("quote_texts") or []

    quote_enc = None
    if quotes:
        quote_enc = encrypt_text(
            json.dumps(quotes, ensure_ascii=False),
            table="evidence_packs",
            field="quote",
            record_id=pack_id,
        )

    abstain_reason = result.get("abstain_reason")
    abstain_reason_enc = None
    if abstain_reason:
        abstain_reason_enc = encrypt_text(
            abstain_reason,
            table="evidence_packs",
            field="abstain_reason",
            record_id=pack_id,
        )

    pack = EvidencePack(
        id=pack_id,
        submission_id=submission_id,
        detection_id=detection_id,
        route_tier=result["route_tier"],
        confidence=result["confidence"],
        abstain=result["abstain"],
        abstain_reason_enc=abstain_reason_enc,
        feature_attribution=result.get("features") or [],
        paragraph_evidence=result.get("paragraphs") or [],
        suspicious_sentences=_mask_quotes(quotes),
        similar_sources=result.get("similar_sources") or [],
        metadata_anomalies=result.get("metadata_anomalies") or [],
        limitations=result.get("limitations") or [],
        engine_versions=result.get("engine_versions") or {},
        threshold_snapshot=result.get("threshold_snapshot") or {},
        quote_enc=quote_enc,
    )
    session.add(pack)
    await session.flush()
    return pack


def decrypt_quotes(pack: EvidencePack) -> list[str]:
    """解密证据包中的可疑句子（仅授权对象可见）。"""
    if not pack.quote_enc:
        return []
    raw = decrypt_text(
        pack.quote_enc, table="evidence_packs", field="quote", record_id=pack.id
    )
    return json.loads(raw)


def decrypt_abstain_reason(pack: EvidencePack) -> str | None:
    if not pack.abstain_reason_enc:
        return None
    return decrypt_text(
        pack.abstain_reason_enc,
        table="evidence_packs",
        field="abstain_reason",
        record_id=pack.id,
    )


def to_evidence_dict(pack: EvidencePack, *, include_quotes: bool) -> dict:
    """构造证据包响应。include_quotes=True 时附带解密引文与弃权原因（教师/管理员）。"""
    data = {
        "id": pack.id,
        "submission_id": pack.submission_id,
        "detection_id": pack.detection_id,
        "route_tier": pack.route_tier,
        "confidence": pack.confidence,
        "abstain": pack.abstain,
        "feature_attribution": pack.feature_attribution,
        "paragraph_evidence": pack.paragraph_evidence,
        "suspicious_sentences": pack.suspicious_sentences,
        "similar_sources": pack.similar_sources,
        "metadata_anomalies": pack.metadata_anomalies,
        "limitations": pack.limitations,
        "engine_versions": pack.engine_versions,
        "threshold_snapshot": pack.threshold_snapshot,
        "created_at": pack.created_at.isoformat() if pack.created_at else None,
    }
    if include_quotes:
        data["suspicious_sentences_text"] = decrypt_quotes(pack)
        data["abstain_reason"] = decrypt_abstain_reason(pack)
    return data


def build_snapshot(pack: EvidencePack, *, include_quotes: bool = True) -> dict:
    """构造可导出的申诉材料快照（读取既有字段，不重新计算）。"""
    snapshot = to_evidence_dict(pack, include_quotes=include_quotes)
    snapshot["snapshot_immutable"] = True
    return snapshot
