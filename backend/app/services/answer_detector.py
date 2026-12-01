"""答案检测（AI 率 + 切题度 + 与原文 5-gram 重合率）。

纯逻辑，便于测试与复用；Mock 模式下 AI 率由内容哈希稳定派生。
"""

import hashlib

from app.services.multi_signal import jaccard

ANSWER_AI_THRESHOLD = 0.6
ANSWER_RELEVANCE_MIN = 0.6
ANSWER_COPY_MAX = 0.5
ANSWER_MIN_CHARS = 20


def _mock_ai_score(text: str) -> float:
    digest = int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16)
    return round((digest % 1000) / 1000.0, 4)


def _cjk_length(text: str) -> int:
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


def assess_answer(
    answer_text: str,
    *,
    reference_answer: str,
    article_text: str,
    use_mock: bool = True,
    ai_score: float | None = None,
) -> dict:
    """评估答案：返回 ai_score、relevance、copy_ratio、是否通过与具体原因。"""
    score = _mock_ai_score(answer_text) if ai_score is None else ai_score
    relevance = jaccard(answer_text, reference_answer)
    copy_ratio = jaccard(answer_text, article_text)
    length = _cjk_length(answer_text)

    reasons: list[str] = []
    if score >= ANSWER_AI_THRESHOLD:
        reasons.append(f"答案 AI 率偏高（{score:.2f} ≥ {ANSWER_AI_THRESHOLD}）")
    if relevance < ANSWER_RELEVANCE_MIN:
        reasons.append(f"答案与参考答案切题度不足（{relevance:.2f} < {ANSWER_RELEVANCE_MIN}）")
    if copy_ratio > ANSWER_COPY_MAX:
        reasons.append(f"答案与原文重合度过高（{copy_ratio:.2f} > {ANSWER_COPY_MAX}）")
    if length < ANSWER_MIN_CHARS:
        reasons.append(f"答案中文字数不足（{length} < {ANSWER_MIN_CHARS}）")

    return {
        "ai_score": round(score, 4),
        "relevance": round(relevance, 4),
        "copy_ratio": round(copy_ratio, 4),
        "length": length,
        "passed": not reasons,
        "reasons": reasons,
    }
