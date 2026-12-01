"""选择题答案检测回归：短参考答案按包含匹配，且不强制 20 字。"""

from app.services.answer_detector import assess_answer

ARTICLE = "今天天气晴朗我们一起去公园散步并讨论了周末的计划安排和出行路线"


def test_single_choice_short_reference_passes() -> None:
    result = assess_answer(
        "A. 文章的主要观点与论证方向",
        reference_answer="A",
        article_text=ARTICLE,
        ai_score=0.1,
        min_chars=0,
    )
    assert result["relevance"] == 1.0
    assert result["passed"] is True


def test_single_choice_wrong_option_rejected() -> None:
    result = assess_answer(
        "B. 与文章无关的题外话",
        reference_answer="A",
        article_text=ARTICLE,
        ai_score=0.1,
        min_chars=0,
    )
    assert result["relevance"] == 0.0
    assert result["passed"] is False
