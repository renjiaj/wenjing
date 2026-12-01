"""对抗回归：人类化改写文本仍应保留可解释线索且结果稳定。"""

from pathlib import Path

from app.services.parser import parse_file
from app.services.stats_detector import analyze_document

FIXTURE = Path(__file__).parent / "fixtures" / "adversarial" / "humanized_rewrite.txt"


def test_humanized_rewrite_keeps_signal_and_is_deterministic() -> None:
    parsed = parse_file(str(FIXTURE))
    first = analyze_document(parsed)
    second = analyze_document(parsed)

    assert len(first["features"]) == 6
    assert first["stat_score"] == second["stat_score"]  # 结果确定性

    connector = next(
        item for item in first["features"] if item["key"] == "connector_density"
    )
    assert connector["raw"] > 0  # 人类化改写仍保留模板连接词信号
    assert max(item["score"] for item in first["features"]) > 50
    assert len(first["limitations"]) >= 2
    assert first["limitations"][0]  # 仅作线索，不构成结论
