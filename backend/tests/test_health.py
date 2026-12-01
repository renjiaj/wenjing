"""健康检查接口测试。"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_healthz_returns_ok() -> None:
    """健康检查应返回 200 且包含约定字段。"""
    resp = client.get("/api/v1/healthz")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["status"] == "ok"
    assert data["version"] == "0.1.0"
    assert data["llm_mode"] in ("mock", "real")


def test_root_returns_ok() -> None:
    """根路径应返回服务名与版本。"""
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert "version" in body["data"]
