"""多信号线索（不引入新依赖）。

- 文体统计信号：复用第 3 条（stats_detector）；
- LLM 信号：复用第 4 条（llm_detector）；
- 语义相似线索：与同学生历史提交、同作业其他提交做 5-gram Jaccard 或词频余弦，
  只返回脱敏来源标识（哈希别名）、重合片段哈希与位置，不返回任何原文；
- 元数据异常规则：提交间隔突变、版本字数突变、编辑时间线异常。

默认只影响 confidence、route_tier 与证据解释，不直接修改 final_score；
若需调整融合权重，必须配置化且默认关闭（本模块不修改分数）。
"""

import hashlib
import math
from collections import Counter

SHINGLE_N = 5


def _content_chars(text: str) -> list[str]:
    return [ch for ch in text if ("\u4e00" <= ch <= "\u9fff") or ch.isalnum()]


def _shingle_positions(text: str, n: int = SHINGLE_N) -> dict[str, int]:
    """返回 shingle -> 首次出现的内容序列位置。"""
    seq = _content_chars(text)
    total = len(seq) - n + 1
    mapping: dict[str, int] = {}
    for i in range(max(0, total)):
        gram = "".join(seq[i : i + n])
        if gram not in mapping:
            mapping[gram] = i
    return mapping


def jaccard(text_a: str, text_b: str) -> float:
    """5-gram Jaccard 相似度。"""
    set_a = set(_shingle_positions(text_a))
    set_b = set(_shingle_positions(text_b))
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def cosine_word_freq(text_a: str, text_b: str) -> float:
    """字符词频余弦相似度。"""
    counter_a = Counter(_content_chars(text_a))
    counter_b = Counter(_content_chars(text_b))
    if not counter_a or not counter_b:
        return 0.0
    common = set(counter_a) & set(counter_b)
    dot = sum(counter_a[ch] * counter_b[ch] for ch in common)
    norm_a = math.sqrt(sum(v * v for v in counter_a.values()))
    norm_b = math.sqrt(sum(v * v for v in counter_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _source_alias(source_id: str) -> str:
    """对来源标识做哈希脱敏。"""
    digest = hashlib.sha256(str(source_id).encode("utf-8")).hexdigest()[:10]
    return f"src_{digest}"


def _shingle_hash(gram: str) -> str:
    return hashlib.sha256(gram.encode("utf-8")).hexdigest()[:12]


def compare_with_others(
    target_text: str, others: list[dict], *, source_type: str = "peer"
) -> list[dict]:
    """与若干来源比对，仅返回脱敏标识、重合哈希与位置。"""
    target_positions = _shingle_positions(target_text)
    target_set = set(target_positions)
    results: list[dict] = []
    for other in others:
        other_text = other.get("text", "")
        other_set = set(_shingle_positions(other_text))
        intersection = target_set & other_set
        union = target_set | other_set
        jac = len(intersection) / len(union) if union else 0.0
        cos = cosine_word_freq(target_text, other_text)
        results.append(
            {
                "source_type": source_type,
                "source_alias": _source_alias(other.get("source_id", "")),
                "jaccard": round(jac, 4),
                "cosine": round(cos, 4),
                "overlap_count": len(intersection),
                "overlap_hashes": sorted(_shingle_hash(g) for g in intersection)[:50],
                "positions": sorted(target_positions[g] for g in intersection)[:50],
            }
        )
    return results


def detect_metadata_anomalies(metadata: dict) -> list[dict]:
    """检测元数据异常（不涉及正文内容）。"""
    anomalies: list[dict] = []

    interval = metadata.get("submission_interval_seconds")
    if isinstance(interval, int | float) and interval < metadata.get(
        "min_interval_seconds", 300
    ):
        anomalies.append(
            {
                "rule": "submission_interval_anomaly",
                "severity": "medium",
                "explanation": "两次提交间隔过短",
            }
        )

    previous = metadata.get("previous_char_count")
    current = metadata.get("char_count")
    ratio = metadata.get("char_count_change_ratio")
    if ratio is None and isinstance(previous, int) and isinstance(current, int) and previous > 0:
        ratio = abs(current - previous) / previous
    if isinstance(ratio, int | float) and ratio > metadata.get(
        "max_char_change_ratio", 0.5
    ):
        anomalies.append(
            {
                "rule": "version_char_jump",
                "severity": "medium",
                "explanation": "版本字数突变",
            }
        )

    edit_seconds = metadata.get("edit_seconds")
    length = metadata.get("char_count")
    if (
        isinstance(edit_seconds, int | float)
        and isinstance(length, int)
        and length > 0
        and edit_seconds < length * metadata.get("min_seconds_per_char", 0.2)
    ):
        anomalies.append(
            {
                "rule": "edit_timeline_anomaly",
                "severity": "low",
                "explanation": "编辑时长与篇幅不匹配",
            }
        )

    if metadata.get("edit_timeline_out_of_order"):
        anomalies.append(
            {
                "rule": "edit_timeline_order",
                "severity": "medium",
                "explanation": "编辑时间线顺序异常",
            }
        )

    return anomalies


def analyze_multi_signal(
    target_text: str,
    *,
    history_submissions: list[dict] | None = None,
    peer_submissions: list[dict] | None = None,
    metadata: dict | None = None,
) -> dict:
    """汇总多信号线索。返回脱敏相似线索、元数据异常与一致性分数。"""
    history = compare_with_others(
        target_text, history_submissions or [], source_type="history"
    )
    peers = compare_with_others(
        target_text, peer_submissions or [], source_type="peer"
    )
    matches = history + peers
    anomalies = detect_metadata_anomalies(metadata or {})

    max_similarity = max((m["jaccard"] for m in matches), default=0.0)

    # 一致性：高相似或元数据异常会降低"多信号一致性"，仅用于置信度与路由
    penalty = 0.0
    if max_similarity >= 0.6:
        penalty += 0.4
    if anomalies:
        penalty += 0.2
    consistency = round(max(0.0, 1.0 - penalty), 2)

    return {
        "similarity_matches": matches,
        "metadata_anomalies": anomalies,
        "max_similarity": round(max_similarity, 4),
        "multi_signal_consistency": consistency,
        "note": "多信号仅影响置信度、路由与证据解释，不直接修改融合分数",
    }
