"""remote 模式降级测试：远程不可用时回退本地且不得进入高置信。"""

from app.core.config import settings
from app.services import detection_service
from app.services.parser import parse_text

LONG_TEXT = (
    "阅读是一件需要耐心的事。有人喜欢在清晨翻开一本书，也有人习惯在深夜做笔记。"
    "不同的时间，不同的心境，读出来的味道往往并不相同。遇到晦涩的段落，我常常先跳过去，"
    "等读到后面再回过头来看，很多疑问就自然而然解开了。读书笔记不必写得太工整，"
    "哪怕只是几行零散的感想，日子久了翻回去，也能看见自己走过的路。"
    "我始终觉得，读书不是为了炫耀读过多少本，而是为了让自己的想法慢慢长出筋骨。"
)


async def test_remote_unavailable_falls_back_and_not_high(monkeypatch) -> None:
    monkeypatch.setattr(settings, "DETECTOR_MODE", "remote")
    # 指向不可达端口，触发连接失败 → 降级回 local
    monkeypatch.setattr(settings, "MODELARTS_ENDPOINT", "http://127.0.0.1:9")
    monkeypatch.setattr(settings, "MODELARTS_TIMEOUT", 2)

    parsed = parse_text(LONG_TEXT)
    result = await detection_service.run_detection(parsed)

    assert result["degraded"] is True
    assert result["route_tier"] == "INSUFFICIENT_EVIDENCE"
    assert result["abstain"] is True
    assert "远程推理不可用" in (result["abstain_reason"] or "")
    assert result["route_tier"] != "HIGH_CONFIDENCE_SUSPICIOUS"


async def test_local_mode_unchanged(monkeypatch) -> None:
    monkeypatch.setattr(settings, "DETECTOR_MODE", "local")
    monkeypatch.setattr(settings, "MODELARTS_ENDPOINT", "")

    parsed = parse_text(LONG_TEXT)
    result = await detection_service.run_detection(parsed)
    assert "remote" not in (result.get("engine_versions") or {})
    assert result["final_score"] >= 0
