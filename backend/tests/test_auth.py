"""认证接口测试：注册登录成功、错误密码锁定、越权 403、弱密码拒绝。"""

import uuid

from fastapi.testclient import TestClient


def _unique_username() -> str:
    return f"stu_{uuid.uuid4().hex[:10]}"


def test_register_login_me_success(client: TestClient) -> None:
    """注册 → 登录 → 获取当前用户 全链路成功。"""
    username = _unique_username()
    password = "Passw0rd1"

    resp = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "display_name": "张三"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["code"] == 0
    assert resp.json()["data"]["role"] == "student"

    resp = client.post(
        "/api/v1/auth/login", json={"username": username, "password": password}
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["expires_in"] == 900  # 15 分钟

    token = data["access_token"]
    resp = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["username"] == username


def test_weak_password_rejected(client: TestClient) -> None:
    """弱密码（不足 8 位或缺少字母数字）应被拒绝（422）。"""
    resp = client.post(
        "/api/v1/auth/register",
        json={"username": _unique_username(), "password": "short"},
    )
    assert resp.status_code == 422


def test_wrong_password_lockout(client: TestClient) -> None:
    """错误密码 5 次后账号锁定，正确密码也返回 423。"""
    username = _unique_username()
    password = "Passw0rd1"
    client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password},
    )

    for _ in range(5):
        resp = client.post(
            "/api/v1/auth/login",
            json={"username": username, "password": "WrongPass1"},
        )
        assert resp.status_code in (401, 423)

    resp = client.post(
        "/api/v1/auth/login", json={"username": username, "password": password}
    )
    assert resp.status_code == 423
    assert resp.json()["code"] == 11005


def test_forbidden_admin_endpoint(client: TestClient) -> None:
    """普通学生访问管理员接口应返回 403。"""
    username = _unique_username()
    password = "Passw0rd1"
    client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password},
    )
    resp = client.post(
        "/api/v1/auth/login", json={"username": username, "password": password}
    )
    token = resp.json()["data"]["access_token"]

    resp = client.get(
        "/api/v1/admin/audit/verify",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


def test_me_without_token_unauthorized(client: TestClient) -> None:
    """未携带令牌访问 /me 应返回 401。"""
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401
