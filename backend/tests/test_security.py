"""第7条安全测试：越权、上传校验、XSS、锁定、限流、导出隔离、响应头。"""

import uuid

from app.core import rate_limit

LONG_TEXT = (
    "阅读是一件需要耐心的事。有人喜欢在清晨翻开一本书，也有人习惯在深夜做笔记。"
    "不同的时间，不同的心境，读出来的味道往往并不相同。遇到晦涩的段落，我常常先跳过去，"
    "等读到后面再回过头来看，很多疑问就自然而然解开了。读书笔记不必写得太工整，"
    "哪怕只是几行零散的感想，日子久了翻回去，也能看见自己走过的路。"
    "我始终觉得，读书不是为了炫耀读过多少本，而是为了让自己的想法慢慢长出筋骨。"
)


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _login(client, username: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["access_token"]


def _student(client) -> str:
    username = f"sec_{uuid.uuid4().hex[:10]}"
    client.post("/api/v1/auth/register", json={"username": username, "password": "Passw0rd1"})
    return _login(client, username, "Passw0rd1")


def _admin(client) -> str:
    return _login(client, "admin", "ChangeMe123!")


def _assignment(client, admin: str, high: float = 300) -> str:
    course = client.post(
        "/api/v1/courses", json={"name": f"安全课-{uuid.uuid4().hex[:6]}"}, headers=_h(admin)
    ).json()["data"]["id"]
    assignment = client.post(
        "/api/v1/assignments",
        json={"course_id": course, "title": "安全作业"},
        headers=_h(admin),
    ).json()["data"]["id"]
    client.put(
        "/api/v1/admin/policies",
        json={"scope": "ASSIGNMENT", "scope_id": assignment, "high_threshold": high},
        headers=_h(admin),
    )
    return assignment


def _upload(
    client,
    token: str,
    assignment: str,
    text: str = LONG_TEXT,
    name: str = "a.txt",
    raw: bytes | None = None,
):
    content = raw if raw is not None else text.encode("utf-8")
    return client.post(
        "/api/v1/submissions",
        data={"assignment_id": assignment},
        files={"file": (name, content, "application/octet-stream")},
        headers=_h(token),
    )


def test_evidence_and_export_cross_student_forbidden(client) -> None:
    admin = _admin(client)
    assignment = _assignment(client, admin)
    owner = _student(client)
    other = _student(client)
    sid = _upload(client, owner, assignment).json()["data"]["submission"]["id"]

    assert client.get(f"/api/v1/submissions/{sid}/evidence", headers=_h(owner)).status_code == 200
    assert client.get(f"/api/v1/submissions/{sid}/evidence", headers=_h(other)).status_code == 403
    assert (
        client.get(
            f"/api/v1/submissions/{sid}/evidence/export?format=md", headers=_h(other)
        ).status_code
        == 403
    )


def test_process_cross_student_forbidden(client) -> None:
    admin = _admin(client)
    assignment = _assignment(client, admin)
    owner = _student(client)
    other = _student(client)
    sid = _upload(client, owner, assignment).json()["data"]["submission"]["id"]

    assert client.get(f"/api/v1/submissions/{sid}/process", headers=_h(other)).status_code == 403
    resp = client.post(
        "/api/v1/process/events",
        json={"submission_id": sid, "event_type": "NOTE", "payload": "越权写入"},
        headers=_h(other),
    )
    assert resp.status_code == 403


def test_appeal_cross_student_forbidden(client) -> None:
    admin = _admin(client)
    assignment = _assignment(client, admin)
    owner = _student(client)
    other = _student(client)
    sid = _upload(client, owner, assignment).json()["data"]["submission"]["id"]

    appeal = client.post(
        "/api/v1/appeals", json={"submission_id": sid, "reason": "申请复核"}, headers=_h(owner)
    ).json()["data"]
    resp = client.get(f"/api/v1/appeals/{appeal['appeal_id']}/evidence", headers=_h(other))
    assert resp.status_code == 403


def test_explainability_admin_only(client) -> None:
    admin = _admin(client)
    assignment = _assignment(client, admin)
    student = _student(client)
    sid = _upload(client, student, assignment).json()["data"]["submission"]["id"]

    assert (
        client.get(f"/api/v1/admin/explainability/{sid}", headers=_h(student)).status_code == 403
    )
    assert client.get(f"/api/v1/admin/explainability/{sid}", headers=_h(admin)).status_code == 200


def test_upload_oversize_rejected(client) -> None:
    admin = _admin(client)
    assignment = _assignment(client, admin)
    student = _student(client)
    resp = _upload(client, student, assignment, raw=b"a" * (10 * 1024 * 1024 + 1))
    assert resp.status_code == 400
    assert "10MB" in resp.json()["message"]


def test_forged_extension_rejected(client) -> None:
    admin = _admin(client)
    assignment = _assignment(client, admin)
    student = _student(client)

    text_binary = _upload(client, student, assignment, raw=b"\x00\x01\x02binary", name="fake.txt")
    assert text_binary.status_code == 400

    docx_fake = _upload(client, student, assignment, raw=b"not a zip", name="fake.docx")
    assert docx_fake.status_code == 400


def test_xss_payload_not_reflected_and_username_charset(client) -> None:
    admin = _admin(client)
    assignment = _assignment(client, admin)
    student = _student(client)
    sid = _upload(client, student, assignment).json()["data"]["submission"]["id"]

    payload = "<script>alert(1)</script>"
    resp = client.post(
        "/api/v1/process/events",
        json={"submission_id": sid, "event_type": "NOTE", "payload": payload},
        headers=_h(student),
    )
    assert resp.status_code == 200
    timeline = client.get(f"/api/v1/submissions/{sid}/process", headers=_h(student))
    assert "<script>" not in timeline.text  # 过程接口只返回元数据，不回显载荷

    bad_username = client.post(
        "/api/v1/auth/register", json={"username": "<script>", "password": "Passw0rd1"}
    )
    assert bad_username.status_code == 422


def test_login_lock_returns_remaining_time(client) -> None:
    username = f"lock_{uuid.uuid4().hex[:8]}"
    client.post("/api/v1/auth/register", json={"username": username, "password": "Passw0rd1"})
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"username": username, "password": "WrongPass1"})
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": "Passw0rd1"})
    assert resp.status_code == 423
    assert resp.json()["code"] == 11005
    assert "剩余" in resp.json()["message"] or "分钟" in resp.json()["message"]


def test_rate_limit_auth(client, monkeypatch) -> None:
    monkeypatch.setattr(rate_limit, "_enabled", True)
    rate_limit.reset()
    username = f"rate_{uuid.uuid4().hex[:8]}"
    client.post("/api/v1/auth/register", json={"username": username, "password": "Passw0rd1"})

    statuses = []
    for _ in range(12):
        resp = client.post(
            "/api/v1/auth/login", json={"username": username, "password": "Passw0rd1"}
        )
        statuses.append(resp.status_code)
    assert 429 in statuses
    rate_limit.reset()


def test_security_headers_and_request_id(client) -> None:
    resp = client.get("/api/v1/healthz")
    assert resp.headers.get("X-Request-ID")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert "samesite=lax" in resp.headers.get("set-cookie", "").lower()
