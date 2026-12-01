"""指标接口测试：字段存在、类型正确、检测会被计数。"""

import uuid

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


def test_metrics_endpoint_returns_observability_fields(client) -> None:
    admin = _login(client, "admin", "ChangeMe123!")
    course = client.post(
        "/api/v1/courses", json={"name": f"指标课-{uuid.uuid4().hex[:6]}"}, headers=_h(admin)
    ).json()["data"]["id"]
    assignment = client.post(
        "/api/v1/assignments",
        json={"course_id": course, "title": "指标作业"},
        headers=_h(admin),
    ).json()["data"]["id"]
    client.put(
        "/api/v1/admin/policies",
        json={"scope": "ASSIGNMENT", "scope_id": assignment, "high_threshold": 300},
        headers=_h(admin),
    )

    username = f"metric_{uuid.uuid4().hex[:8]}"
    client.post("/api/v1/auth/register", json={"username": username, "password": "Passw0rd1"})
    student = _login(client, username, "Passw0rd1")
    client.post(
        "/api/v1/submissions",
        data={"assignment_id": assignment},
        files={"file": ("m.txt", LONG_TEXT.encode("utf-8"), "text/plain")},
        headers=_h(student),
    )

    resp = client.get("/api/v1/metrics", headers=_h(admin))
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    for key in (
        "requests_total",
        "detections_total",
        "avg_detection_latency_ms",
        "llm_failures",
        "degraded_total",
        "route_tier_distribution",
        "abstain_rate",
        "manual_review_queue_length",
        "teacher_review_avg_latency_ms",
        "evidence_export_count",
    ):
        assert key in data
    assert data["requests_total"] > 0
    assert data["detections_total"] >= 1
