"""检测演示 CLI（第4条）。

用法（在 backend 目录下）：
    python scripts/detect_demo.py "要检测的一段文本"
    python scripts/detect_demo.py path/to/article.txt
    python scripts/detect_demo.py            # 使用内置示例文本

输出完整 JSON，含 features、paragraphs、final_score、risk_level、route_tier、
confidence、abstain、degraded。无 LLM_BASE_URL 或 LLM_MOCK=true 时自动离线降级。
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

# 允许从 backend 目录直接运行 scripts 下的脚本
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402
from app.services.fusion import fuse  # noqa: E402
from app.services.llm_detector import safe_detect  # noqa: E402
from app.services.parser import parse_file, parse_text  # noqa: E402
from app.services.routing import RoutingInput, route  # noqa: E402
from app.services.stats_detector import analyze_document  # noqa: E402

DEFAULT_TEXT = (
    "阅读是一件需要耐心的事。有人喜欢在清晨翻开一本书，也有人习惯在深夜做笔记。"
    "不同的时间，不同的心境，读出来的味道往往并不相同。遇到晦涩的段落，我常常先跳过去，"
    "等读到后面再回过头来看，很多疑问就自然而然解开了。读书笔记不必写得太工整，"
    "哪怕只是几行零散的感想，日子久了翻回去，也能看见自己走过的路。"
    "我始终觉得，读书不是为了炫耀读过多少本，而是为了让自己的想法慢慢长出筋骨。"
    "一本书读完，能记住的也许只有一两句话，但那一两句话，可能在某个时刻突然派上用场。"
    "写作也是这样，急不得，也装不出来。"
)


def analyze(parsed: dict) -> dict:
    """对解析后的文档执行统计检测 + LLM 检测 + 融合 + 路由，返回完整结果。"""
    stats = analyze_document(parsed)
    use_mock = settings.LLM_MOCK or not settings.LLM_BASE_URL
    llm = asyncio.run(safe_detect(parsed["paragraphs"], use_mock=use_mock))
    fused = fuse(
        stats["stat_score"], llm.overall_ai_probability, degraded=llm.degraded
    )
    routing = route(
        RoutingInput(
            final_score=fused.final_score,
            stat_score=fused.stat_score,
            llm_score=fused.llm_score,
            char_count=parsed["char_count"],
            degraded=fused.degraded,
            low_confidence=fused.low_confidence,
            mock=llm.mock,
        )
    )
    return {
        "filename": parsed["filename"],
        "char_count": parsed["char_count"],
        "features": stats["features"],
        "paragraphs": stats["paragraphs_meta"],
        "stat_score": stats["stat_score"],
        "llm": {
            "overall_ai_probability": llm.overall_ai_probability,
            "mock": llm.mock,
            "degraded": llm.degraded,
            "degraded_reason": llm.degraded_reason,
            "paragraphs": llm.paragraphs,
        },
        "final_score": fused.final_score,
        "risk_level": fused.risk_level,
        "low_confidence": fused.low_confidence,
        "route_tier": routing.route_tier,
        "confidence": routing.confidence,
        "abstain": routing.abstain,
        "degraded": llm.degraded,
        "limitations": stats["limitations"],
        "disclaimer": llm.disclaimer,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="文镜检测演示 CLI")
    parser.add_argument("text", nargs="?", help="要检测的文本或文件路径")
    args = parser.parse_args()

    if args.text:
        candidate = Path(args.text)
        if candidate.exists() and candidate.is_file():
            parsed = parse_file(str(candidate))
        else:
            parsed = parse_text(args.text, filename="inline")
    else:
        parsed = parse_text(DEFAULT_TEXT, filename="demo.txt")

    print(json.dumps(analyze(parsed), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
