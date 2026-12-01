"""统计特征检测测试：AI/human 分差、归因排序、limitations、空/短样本。"""

from pathlib import Path

from app.services.parser import parse_file, parse_text
from app.services.stats_detector import analyze_document

FIXTURES = Path(__file__).parent / "fixtures"
AI_FIXTURE = FIXTURES / "ai_style.txt"
HUMAN_FIXTURE = FIXTURES / "human_style.txt"


def test_ai_sample_scores_higher_than_human() -> None:
    """AI 风格样本的统计分应至少比人类风格样本高 15 分。"""
    ai_result = analyze_document(parse_file(str(AI_FIXTURE)))
    human_result = analyze_document(parse_file(str(HUMAN_FIXTURE)))

    assert ai_result["insufficient_sample"] is False
    assert human_result["insufficient_sample"] is False
    gap = ai_result["stat_score"] - human_result["stat_score"]
    assert gap >= 15, f"分差不足：AI={ai_result['stat_score']}, Human={human_result['stat_score']}"


def test_features_structure_and_weighted_sum() -> None:
    """features 结构完整，contribution=score×weight，且加权和等于 stat_score。"""
    result = analyze_document(parse_file(str(AI_FIXTURE)))
    features = result["features"]
    assert len(features) == 6
    keys = {f["key"] for f in features}
    assert keys == {
        "sentence_length_cv",
        "paragraph_length_cv",
        "connector_density",
        "repeated_5gram",
        "punctuation_entropy",
        "bigram_diversity",
    }
    for feature in features:
        assert 0.0 <= feature["score"] <= 100.0
        assert abs(feature["contribution"] - round(feature["score"] * feature["weight"], 4)) < 1e-6
    total = sum(f["contribution"] for f in features)
    assert abs(total - result["stat_score"]) < 0.01


def test_feature_contribution_ordering() -> None:
    """特征贡献可按贡献值降序排序，供证据包归因使用。"""
    result = analyze_document(parse_file(str(AI_FIXTURE)))
    contributions = [f["contribution"] for f in result["features"]]
    ordered = sorted(result["features"], key=lambda f: f["contribution"], reverse=True)
    assert [f["contribution"] for f in ordered] == sorted(contributions, reverse=True)
    assert ordered[0]["contribution"] >= ordered[-1]["contribution"]


def test_limitations_present() -> None:
    """输出必须包含规定的免责与纠偏说明。"""
    result = analyze_document(parse_text("测试内容。" * 60))
    limitations = result["limitations"]
    assert len(limitations) >= 2
    assert any("只作线索" in item for item in limitations)
    assert any(
        "不等于 AI" in item and "不得据此提高分数" in item for item in limitations
    )


def test_empty_text_no_crash() -> None:
    """空文本不应崩溃，返回 6 个特征且分数为 0。"""
    result = analyze_document(parse_text(""))
    assert result["char_count"] == 0
    assert result["stat_score"] == 0.0
    assert len(result["features"]) == 6


def test_paragraphs_meta_fields() -> None:
    """paragraphs_meta 含字数、句数、字符区间。"""
    result = analyze_document(parse_file(str(HUMAN_FIXTURE)))
    for item in result["paragraphs_meta"]:
        assert set(item.keys()) == {"index", "char_count", "sentence_count", "char_range"}
        assert item["char_range"][1] - item["char_range"][0] == item["char_count"]
