"""大模型分段检测（华为云 ModelArts Studio DeepSeek，OpenAI 兼容）。

- 通过 httpx.AsyncClient 调用 {LLM_BASE_URL}/chat/completions，temperature=0.1；
- response_format 优先 json_object，不支持（HTTP 400）则回退并从文本中提取 JSON；
- 超时 60s，超时重试 2 次指数退避；401/429/5xx 统一抛 LLMUnavailable；
- 每段截断到 ≤800 字；段落数 >20 时等距抽样并标注 sampled=true；
- 用 Pydantic 校验输出（概率 0-1、段落索引连续、缺字段即降级）；解析失败重试 1 次；
- LLM_MOCK=true 时用 sha256(text) 派生稳定伪概率（0.2-0.95），不发网络请求，结果可复现，
  并标记 degraded=True / mock=True。

本模块不写数据库，不自动裁决学术不端，不输出单一确定 AI 率作为事实。
"""

import asyncio
import hashlib
import json
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import settings

LLM_SEGMENT_MAX_CHARS = 800
MOCK_PROB_MIN = 0.2
MOCK_PROB_MAX = 0.95

DISCLAIMER = "检测结果仅供教师复核参考，不构成学术不端结论。"
DEGRADED_DISCLAIMER = "降级检测，不得作为处分依据；本结果不构成学术不端结论。"

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "detect_article.txt"


class LLMUnavailable(Exception):
    """LLM 服务不可用（鉴权失败、限流、服务端错误、超时等）。"""


class LLMParagraph(BaseModel):
    """单段落 LLM 判定结果。"""

    index: int
    ai_probability: float = Field(ge=0.0, le=1.0)
    signals: list[str]
    reason: str


class LLMRawOutput(BaseModel):
    """LLM 原始输出（全部字段必填，缺字段即校验失败）。"""

    paragraphs: list[LLMParagraph]
    overall_ai_probability: float = Field(ge=0.0, le=1.0)
    suspicious_sentences: list[str]
    suggestions: list[str]


class LLMDetectResult(BaseModel):
    """对外统一的检测结果。"""

    overall_ai_probability: float
    paragraphs: list[dict]
    suspicious_sentences: list[str]
    suggestions: list[str]
    mock: bool = False
    degraded: bool = False
    degraded_reason: str | None = None
    sampled: bool = False
    disclaimer: str = DISCLAIMER


def load_system_prompt() -> str:
    """读取系统提示词。"""
    return _PROMPT_PATH.read_text(encoding="utf-8")


def prepare_paragraphs(
    paragraphs: list[str],
    *,
    max_paragraphs: int | None = None,
    max_chars: int = LLM_SEGMENT_MAX_CHARS,
) -> tuple[list[str], bool]:
    """截断每段到 max_chars；超过 max_paragraphs 时等距抽样，返回 (段落列表, 是否抽样)。"""
    limit = max_paragraphs or settings.LLM_MAX_PARAGRAPHS
    cleaned = [p.strip()[:max_chars] for p in paragraphs if p and p.strip()]
    sampled = False
    if len(cleaned) > limit:
        step = len(cleaned) / limit
        indices = [min(int(i * step), len(cleaned) - 1) for i in range(limit)]
        cleaned = [cleaned[i] for i in indices]
        sampled = True
    return cleaned, sampled


def _mock_prob(text: str) -> float:
    """由 sha256(text) 派生稳定伪概率，范围 [0.2, 0.95]，结果可复现。"""
    digest = int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16)
    ratio = (digest % 1000) / 1000.0
    return round(MOCK_PROB_MIN + ratio * (MOCK_PROB_MAX - MOCK_PROB_MIN), 4)


def _mock_result(paragraphs: list[str]) -> LLMDetectResult:
    prepared, sampled = prepare_paragraphs(paragraphs)
    joined = "\n\n".join(prepared)
    paragraph_items = [
        {
            "index": idx,
            "ai_probability": _mock_prob(p),
            "signals": ["mock_derived"],
            "reason": "离线降级：基于内容哈希的稳定伪概率",
            "sampled": sampled,
        }
        for idx, p in enumerate(prepared)
    ]
    return LLMDetectResult(
        overall_ai_probability=_mock_prob(joined),
        paragraphs=paragraph_items,
        suspicious_sentences=[],
        suggestions=["降级检测仅供参考，请结合人工判断"],
        mock=True,
        degraded=True,
        degraded_reason="LLM_MOCK 离线降级检测，未发起网络请求",
        sampled=sampled,
        disclaimer=DEGRADED_DISCLAIMER,
    )


def _degraded_result(reason: str, *, sampled: bool = False) -> LLMDetectResult:
    return LLMDetectResult(
        overall_ai_probability=0.0,
        paragraphs=[],
        suspicious_sentences=[],
        suggestions=[],
        mock=False,
        degraded=True,
        degraded_reason=reason,
        sampled=sampled,
        disclaimer=DEGRADED_DISCLAIMER,
    )


def build_messages(paragraphs: list[str]) -> list[dict]:
    """构造 chat messages：系统提示词 + 用户段落数据。"""
    system_prompt = load_system_prompt()
    user_content = json.dumps(
        {
            "paragraphs": [
                {"index": idx, "text": text} for idx, text in enumerate(paragraphs)
            ]
        },
        ensure_ascii=False,
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]


async def _call_chat(messages: list[dict], *, response_format: bool = True) -> str:
    """调用 LLM 接口，返回 content 文本。

    超时重试 2 次（指数退避）；401/429/5xx 抛 LLMUnavailable；
    response_format 不支持（400）时回退为不使用 json_object。
    """
    url = settings.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    payload: dict = {
        "model": settings.LLM_MODEL,
        "messages": messages,
        "temperature": 0.1,
    }
    if response_format:
        payload["response_format"] = {"type": "json_object"}
    headers = {
        "Authorization": f"Bearer {settings.LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    last_exc: Exception | None = None

    for attempt in range(3):  # 首次 + 2 次重试
        try:
            async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT) as client:
                resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code == 400 and response_format:
                return await _call_chat(messages, response_format=False)
            if resp.status_code in (401, 403, 429) or resp.status_code >= 500:
                raise LLMUnavailable(f"LLM 服务不可用：HTTP {resp.status_code}")
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except httpx.TimeoutException as exc:
            last_exc = exc
            if attempt < 2:
                await asyncio.sleep(2**attempt)
                continue
            raise LLMUnavailable("LLM 请求超时") from exc
        except LLMUnavailable:
            raise
        except httpx.HTTPError as exc:
            raise LLMUnavailable(f"LLM 请求失败：{exc}") from exc

    raise LLMUnavailable("LLM 请求失败") from last_exc


def _extract_json(content: str) -> dict:
    """从文本中提取 JSON：优先整体解析，失败则截取首个 { 到末个 }。"""
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("响应中未找到 JSON") from None
        return json.loads(content[start : end + 1])


def _validate_raw(data: dict, expected_count: int) -> LLMRawOutput:
    """Pydantic 校验并检查段落索引连续、数量匹配。"""
    raw = LLMRawOutput.model_validate(data)
    indices = [p.index for p in raw.paragraphs]
    if indices != list(range(len(raw.paragraphs))):
        raise ValueError("段落索引不连续")
    if len(raw.paragraphs) != expected_count:
        raise ValueError("段落数量与输入不匹配")
    return raw


def _to_result(
    raw: LLMRawOutput, prepared: list[str], sampled: bool
) -> LLMDetectResult:
    paragraphs = [
        {
            "index": p.index,
            "ai_probability": p.ai_probability,
            "signals": p.signals,
            "reason": p.reason,
            "sampled": sampled,
        }
        for p in raw.paragraphs
    ]
    return LLMDetectResult(
        overall_ai_probability=raw.overall_ai_probability,
        paragraphs=paragraphs,
        suspicious_sentences=raw.suspicious_sentences[:10],
        suggestions=raw.suggestions[:5],
        mock=False,
        degraded=False,
        degraded_reason=None,
        sampled=sampled,
        disclaimer=DISCLAIMER,
    )


async def detect_paragraphs(
    paragraphs: list[str], *, use_mock: bool = False
) -> LLMDetectResult:
    """分段检测主入口。use_mock=True 时走离线降级；网络问题抛 LLMUnavailable。"""
    if use_mock:
        return _mock_result(paragraphs)

    prepared, sampled = prepare_paragraphs(paragraphs)
    if not prepared:
        return _degraded_result("无有效段落，判定为证据不足", sampled=sampled)

    messages = build_messages(prepared)
    last_error: Exception | None = None

    # 解析失败重试 1 次：共 2 次尝试
    for _ in range(2):
        try:
            content = await _call_chat(messages)
            data = _extract_json(content)
            raw = _validate_raw(data, len(prepared))
            return _to_result(raw, prepared, sampled)
        except LLMUnavailable:
            raise
        except (ValueError, ValidationError) as exc:
            last_error = exc

    reason = f"LLM 输出解析或校验失败：{type(last_error).__name__ if last_error else '未知'}"
    return _degraded_result(reason, sampled=sampled)


async def safe_detect(
    paragraphs: list[str], *, use_mock: bool = False
) -> LLMDetectResult:
    """安全检测：网络不可用时返回 degraded 结果，不向上抛异常。"""
    try:
        return await detect_paragraphs(paragraphs, use_mock=use_mock)
    except LLMUnavailable as exc:
        from app.core import metrics

        metrics.record_llm_failure()
        return _degraded_result(f"LLM 不可用，已降级：{exc}")
