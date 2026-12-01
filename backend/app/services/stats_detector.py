"""统计特征检测引擎。

对文本提取 6 维统计特征并加权融合为 0-100 的统计分（越高越像 AI）：

    a) 句长变异系数        权重 0.20（越均匀越像 AI）
    b) 段落长度变异系数    权重 0.15（越均匀越像 AI）
    c) 模板连接词密度      权重 0.25（每百字命中数越高越像 AI）
    d) 重复 5-gram 比率    权重 0.15（重复越多越像 AI）
    e) 标点多样性熵        权重 0.15（熵越低标点越单调、越像 AI）
    f) 词汇多样性(不重复 bigram / 总 bigram) 权重 0.10（越低越像 AI）

统计特征只作线索，不单独构成学术不端结论；文采好、用词高级、逻辑清晰
都不等于 AI，不得据此提高分数。本阶段不调用大模型，不写数据库。
"""

import argparse
import json
import math
import re
import statistics
from typing import Any

from app.services.parser import parse_file

# ---------------- 权重与阈值常量（集中管理） ----------------
WEIGHTS: dict[str, float] = {
    "sentence_length_cv": 0.20,
    "paragraph_length_cv": 0.15,
    "connector_density": 0.25,
    "repeated_5gram": 0.15,
    "punctuation_entropy": 0.15,
    "bigram_diversity": 0.10,
}

CV_CAP = 0.6  # 句长变异系数映射上限
PARA_CV_CAP = 0.6  # 段落长度变异系数映射上限
CONNECTOR_CAP = 6.0  # 每百字连接词命中数映射上限
REPEAT_CAP = 0.25  # 重复 5-gram 比率映射上限
ENTROPY_CAP = 3.0  # 标点熵（bit）映射上限

# 模板连接词表（>= 40 个）
CONNECTOR_WORDS: tuple[str, ...] = (
    "首先",
    "其次",
    "再次",
    "然后",
    "此外",
    "另外",
    "同时",
    "与此同时",
    "因此",
    "因而",
    "所以",
    "从而",
    "进而",
    "而且",
    "并且",
    "然而",
    "但是",
    "不过",
    "尽管",
    "虽然",
    "总之",
    "总而言之",
    "综上所述",
    "总的来说",
    "值得注意的是",
    "需要指出的是",
    "不可否认",
    "显而易见",
    "毫无疑问",
    "众所周知",
    "一方面",
    "另一方面",
    "在某种程度上",
    "换言之",
    "换句话说",
    "例如",
    "比如",
    "具体而言",
    "具体来说",
    "由此可见",
    "基于此",
    "在此基础上",
    "进一步来说",
    "简而言之",
)

LIMITATIONS: list[str] = [
    "统计特征只作线索，不单独构成学术不端结论。",
    "文采好、用词高级、逻辑清晰都不等于 AI，不得据此提高分数。",
    "本阶段为纯统计方法，未接入语义模型，结果可能存在误判，需人工复核。",
    "检测分数仅供教师复核参考，不得直接作为惩罚依据。",
]

_SENTENCE_SPLIT_RE = re.compile(r"[。！？；!?;]")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_PUNCT_CHARS = set("，。！？；：、“”‘’（）《》〈〉【】…—·,.!?;:()[]{}<>-")


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]


def _is_content_char(ch: str) -> bool:
    """内容字符：中文或字母数字（用于 n-gram 计算）。"""
    return ("\u4e00" <= ch <= "\u9fff") or ch.isalnum()


def _content_sequence(text: str) -> list[str]:
    return [ch for ch in text if _is_content_char(ch)]


def _cv(values: list[int]) -> float:
    """变异系数 = 标准差 / 均值（总体标准差）。"""
    if not values:
        return 0.0
    mean = statistics.fmean(values)
    if mean <= 0:
        return 0.0
    return statistics.pstdev(values) / mean


def _feature_sentence_cv(text: str) -> tuple[float, float, str]:
    lengths = [len(s) for s in _split_sentences(text)]
    if len(lengths) < 2:
        return 0.0, 0.0, "句子数量不足，无法计算句长变异系数"
    cv = _cv(lengths)
    score = _clamp(100.0 * (1.0 - cv / CV_CAP))
    explanation = f"句长变异系数={cv:.3f}；越低表示句式越均匀，越像机器生成"
    return round(cv, 4), round(score, 2), explanation


def _feature_paragraph_cv(paragraphs: list[str]) -> tuple[float, float, str]:
    lengths = [len(p) for p in paragraphs if p]
    if len(lengths) < 2:
        return 0.0, 0.0, "段落数量不足，无法计算段落长度变异系数"
    cv = _cv(lengths)
    score = _clamp(100.0 * (1.0 - cv / PARA_CV_CAP))
    explanation = f"段落长度变异系数={cv:.3f}；越低表示段落篇幅越均匀，越像机器生成"
    return round(cv, 4), round(score, 2), explanation


def _feature_connector_density(text: str, char_count: int) -> tuple[float, float, str]:
    if char_count <= 0:
        return 0.0, 0.0, "无有效中文字符，无法计算连接词密度"
    hits = sum(text.count(word) for word in CONNECTOR_WORDS)
    density = hits / char_count * 100.0
    score = _clamp(density / CONNECTOR_CAP * 100.0)
    explanation = (
        f"每百字模板连接词命中 {density:.2f} 次；越高表示模板化表达越明显"
    )
    return round(density, 4), round(score, 2), explanation


def _feature_repeated_5gram(text: str) -> tuple[float, float, str]:
    seq = _content_sequence(text)
    n = 5
    total = len(seq) - n + 1
    if total <= 0:
        return 0.0, 0.0, "文本过短，无法计算 5-gram 重复率"
    grams = ["".join(seq[i : i + n]) for i in range(total)]
    unique = len(set(grams))
    ratio = (total - unique) / total
    score = _clamp(ratio / REPEAT_CAP * 100.0)
    explanation = f"重复 5-gram 比率={ratio:.3f}；越高表示片段重复越多"
    return round(ratio, 4), round(score, 2), explanation


def _feature_punctuation_entropy(text: str) -> tuple[float, float, str]:
    counts: dict[str, int] = {}
    total = 0
    for ch in text:
        if ch in _PUNCT_CHARS:
            counts[ch] = counts.get(ch, 0) + 1
            total += 1
    if total == 0:
        return 0.0, 0.0, "未检测到标点符号，无法计算标点熵"
    entropy = 0.0
    for count in counts.values():
        p = count / total
        entropy -= p * math.log2(p)
    score = _clamp(100.0 * (1.0 - entropy / ENTROPY_CAP))
    explanation = f"标点熵={entropy:.3f} bit；越低表示标点越单调，越像机器生成"
    return round(entropy, 4), round(score, 2), explanation


def _feature_bigram_diversity(text: str) -> tuple[float, float, str]:
    seq = _content_sequence(text)
    total = len(seq) - 1
    if total <= 0:
        return 0.0, 0.0, "文本过短，无法计算 bigram 多样性"
    grams = ["".join(seq[i : i + 2]) for i in range(total)]
    diversity = len(set(grams)) / total
    score = _clamp(100.0 * (1.0 - diversity))
    explanation = f"不重复 bigram 占比={diversity:.3f}；越低表示用词重复度越高"
    return round(diversity, 4), round(score, 2), explanation


def _paragraphs_meta(text: str, paragraphs: list[str]) -> list[dict[str, Any]]:
    """生成每段字数、句数、在全文中的字符区间。"""
    meta: list[dict[str, Any]] = []
    cursor = 0
    for idx, paragraph in enumerate(paragraphs):
        start = cursor
        end = start + len(paragraph)
        meta.append(
            {
                "index": idx,
                "char_count": len(paragraph),
                "sentence_count": len(_split_sentences(paragraph)),
                "char_range": [start, end],
            }
        )
        cursor = end + 2  # 段落之间用 "\n\n" 连接
    return meta


def analyze_document(parsed: dict[str, Any]) -> dict[str, Any]:
    """对解析结果做 6 维统计特征分析并加权融合。"""
    text = parsed["text"]
    paragraphs = parsed["paragraphs"]
    char_count = parsed["char_count"]

    computed = {
        "sentence_length_cv": _feature_sentence_cv(text),
        "paragraph_length_cv": _feature_paragraph_cv(paragraphs),
        "connector_density": _feature_connector_density(text, char_count),
        "repeated_5gram": _feature_repeated_5gram(text),
        "punctuation_entropy": _feature_punctuation_entropy(text),
        "bigram_diversity": _feature_bigram_diversity(text),
    }

    features: list[dict[str, Any]] = []
    total = 0.0
    for key, weight in WEIGHTS.items():
        raw, score, explanation = computed[key]
        contribution = round(score * weight, 4)
        total += contribution
        features.append(
            {
                "key": key,
                "raw": raw,
                "score": score,
                "weight": weight,
                "contribution": contribution,
                "explanation": explanation,
            }
        )

    return {
        "stat_score": round(total, 2),
        "features": features,
        "insufficient_sample": parsed["insufficient_sample"],
        "char_count": char_count,
        "paragraphs_meta": _paragraphs_meta(text, paragraphs),
        "limitations": LIMITATIONS,
    }


def main() -> None:
    """CLI：python -m app.services.stats_detector <文件路径>。"""
    arg_parser = argparse.ArgumentParser(description="文镜统计特征检测 CLI")
    arg_parser.add_argument("path", help="待检测文件路径（.txt/.md/.docx）")
    args = arg_parser.parse_args()

    parsed = parse_file(args.path)
    result = analyze_document(parsed)
    output = {"filename": parsed["filename"], **result}
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
