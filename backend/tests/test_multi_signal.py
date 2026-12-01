"""多信号测试：Jaccard/余弦、脱敏输出、元数据异常、一致性。"""

import json

from app.services.multi_signal import (
    analyze_multi_signal,
    compare_with_others,
    cosine_word_freq,
    detect_metadata_anomalies,
    jaccard,
)

TEXT_A = "人工智能技术正在快速发展。人工智能技术正在深刻改变社会。人工智能技术正在推动进步。"
TEXT_B = TEXT_A


def test_jaccard_identical_and_disjoint() -> None:
    assert jaccard(TEXT_A, TEXT_B) > 0.99
    assert jaccard("甲乙丙丁戊", "子丑寅卯辰") == 0.0


def test_cosine_identical() -> None:
    assert cosine_word_freq(TEXT_A, TEXT_B) > 0.99


def test_compare_returns_desensitized_only() -> None:
    """只返回脱敏别名、重合哈希与位置，不含原文与原始来源标识。"""
    other = {"source_id": "student-123", "text": TEXT_A}
    result = compare_with_others(TEXT_A, [other])
    serialized = json.dumps(result, ensure_ascii=False)

    assert result[0]["source_alias"].startswith("src_")
    assert "student-123" not in serialized
    assert TEXT_A not in serialized
    assert result[0]["overlap_hashes"]
    assert result[0]["positions"]


def test_metadata_anomalies() -> None:
    anomalies = detect_metadata_anomalies(
        {
            "submission_interval_seconds": 10,
            "char_count": 1000,
            "previous_char_count": 100,
            "edit_seconds": 5,
        }
    )
    rules = {item["rule"] for item in anomalies}
    assert "submission_interval_anomaly" in rules
    assert "version_char_jump" in rules
    assert "edit_timeline_anomaly" in rules


def test_analyze_multi_signal_consistency_and_note() -> None:
    result = analyze_multi_signal(
        TEXT_A,
        history_submissions=[{"source_id": "h1", "text": TEXT_B}],
        metadata={},
    )
    assert 0.0 <= result["multi_signal_consistency"] <= 1.0
    assert "不直接修改融合分数" in result["note"]
    assert result["max_similarity"] > 0.9
