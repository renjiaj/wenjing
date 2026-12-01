"""LLM 检测测试：Mock 端到端、JSON 解析失败降级、超时降级、解析成功、抽样、截断。"""

import json

import pytest

from app.services import llm_detector
from app.services.llm_detector import (
    LLMUnavailable,
    detect_paragraphs,
    prepare_paragraphs,
    safe_detect,
)


async def test_mock_end_to_end_reproducible() -> None:
    """Mock 模式：可复现、范围 0.2-0.95、标记 mock/degraded。"""
    paragraphs = ["第一段测试内容。" * 5, "第二段测试内容。" * 5]
    first = await detect_paragraphs(paragraphs, use_mock=True)
    second = await detect_paragraphs(paragraphs, use_mock=True)

    assert first.mock is True
    assert first.degraded is True
    assert first.overall_ai_probability == second.overall_ai_probability
    assert 0.2 <= first.overall_ai_probability <= 0.95
    assert len(first.paragraphs) == 2
    assert "降级" in first.disclaimer


def test_sampling_over_max_paragraphs() -> None:
    """超过 20 段应等距抽样到 20 段并标记 sampled。"""
    paragraphs = [f"第{i}段内容。" for i in range(25)]
    prepared, sampled = prepare_paragraphs(paragraphs, max_paragraphs=20)
    assert len(prepared) == 20
    assert sampled is True


def test_truncate_long_paragraph() -> None:
    """单段超过 800 字应截断。"""
    prepared, sampled = prepare_paragraphs(["甲" * 1000], max_paragraphs=20)
    assert len(prepared[0]) == 800
    assert sampled is False


async def test_json_parse_failure_degrades(monkeypatch) -> None:
    """LLM 返回非 JSON 时，重试一次后降级。"""

    async def fake_call(messages, *, response_format=True):
        return "这不是一个 JSON 响应"

    monkeypatch.setattr(llm_detector, "_call_chat", fake_call)
    result = await detect_paragraphs(["一段用于测试的正文。"], use_mock=False)
    assert result.degraded is True
    assert result.overall_ai_probability == 0.0
    assert "降级" in result.disclaimer


async def test_timeout_raises_and_safe_detect_degrades(monkeypatch) -> None:
    """超时（LLMUnavailable）：detect 抛出，safe_detect 降级。"""

    async def fake_call(messages, *, response_format=True):
        raise LLMUnavailable("LLM 请求超时")

    monkeypatch.setattr(llm_detector, "_call_chat", fake_call)
    with pytest.raises(LLMUnavailable):
        await detect_paragraphs(["一段用于测试的正文。"], use_mock=False)

    result = await safe_detect(["一段用于测试的正文。"], use_mock=False)
    assert result.degraded is True


async def test_valid_output_parsed(monkeypatch) -> None:
    """合法 JSON 输出应被正确解析，suggestions 截断到 5 条。"""
    paragraphs = ["第一段。", "第二段。"]

    async def fake_call(messages, *, response_format=True):
        payload = {
            "paragraphs": [
                {"index": 0, "ai_probability": 0.8, "signals": ["s1"], "reason": "理由一"},
                {"index": 1, "ai_probability": 0.6, "signals": ["s2"], "reason": "理由二"},
            ],
            "overall_ai_probability": 0.7,
            "suspicious_sentences": ["可疑句"],
            "suggestions": ["建议1", "建议2", "建议3", "建议4", "建议5", "建议6"],
        }
        return json.dumps(payload, ensure_ascii=False)

    monkeypatch.setattr(llm_detector, "_call_chat", fake_call)
    result = await detect_paragraphs(paragraphs, use_mock=False)

    assert result.degraded is False
    assert result.overall_ai_probability == 0.7
    assert len(result.paragraphs) == 2
    assert len(result.suggestions) == 5


async def test_missing_field_degrades(monkeypatch) -> None:
    """缺少必填字段（overall_ai_probability）应降级。"""

    async def fake_call(messages, *, response_format=True):
        return json.dumps(
            {
                "paragraphs": [
                    {"index": 0, "ai_probability": 0.5, "signals": [], "reason": "x"}
                ],
                "suspicious_sentences": [],
                "suggestions": [],
            }
        )

    monkeypatch.setattr(llm_detector, "_call_chat", fake_call)
    result = await detect_paragraphs(["一段用于测试的正文。"], use_mock=False)
    assert result.degraded is True


async def test_non_continuous_index_degrades(monkeypatch) -> None:
    """段落索引不连续应降级。"""

    async def fake_call(messages, *, response_format=True):
        return json.dumps(
            {
                "paragraphs": [
                    {"index": 0, "ai_probability": 0.5, "signals": [], "reason": "x"},
                    {"index": 2, "ai_probability": 0.5, "signals": [], "reason": "y"},
                ],
                "overall_ai_probability": 0.5,
                "suspicious_sentences": [],
                "suggestions": [],
            }
        )

    monkeypatch.setattr(llm_detector, "_call_chat", fake_call)
    result = await detect_paragraphs(
        ["第一段。", "第二段。"], use_mock=False
    )
    assert result.degraded is True
