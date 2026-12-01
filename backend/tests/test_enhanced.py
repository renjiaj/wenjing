"""第5条增强用例：快照不可变、过程权限、政策优先级、Mock 不进入高置信、
特征归因/片段定位、校准只读、复核不改阈值。"""

import uuid

from app.services.calibration import threshold_calibration_suggestions

LONG_TEXT = (
    "阅读是一件需要耐心的事。有人喜欢在清晨翻开一本书，也有人习惯在深夜做笔记。"
    "不同的时间，不同的心境，读出来的味道往往并不相同。遇到晦涩的段落，我常常先跳过去，"
    "等读到后面再回过头来看，很多疑问就自然而然解开了。读书笔记不必写得太工整，"
    "哪怕只是几行零散的感想，日子久了翻回去，也能看见自己走过的路。"
    "我始终觉得，读书不是为了炫耀读过多少本，而是为了让自己的想法慢慢长出筋骨。"
)
LONG_TEXT_V2 = LONG_TEXT + "补充：重提交版本增加了新的细节描写，用于对比。"


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _login(client, username: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["access_token"]


def _student(client) -> str:
    username = f"en_{uuid.uuid4().hex[:10]}"
    client.post("/api/v1/auth/register", json={"username": username, "password": "Passw0rd1"})
    return _login(client, username, "Passw0rd1")


def _course_assignment(client, admin: str) -> tuple[str, str]:
    course = client.post(
        "/api/v1/courses", json={"name": f"增强课-{uuid.uuid4().hex[:6]}"}, headers=_h(admin)
    ).json()["data"]["id"]
    assignment = client.post(
        "/api/v1/assignments",
        json={"course_id": course, "title": "增强作业"},
        headers=_h(admin),
    ).json()["data"]["id"]
    return course, assignment


def _policy(client, admin: str, scope: str, scope_id: str | None, high: float) -> None:
    client.put(
        "/api/v1/admin/policies",
        json={"scope": scope, "scope_id": scope_id, "high_threshold": high},
        headers=_h(admin),
    )


def _upload(client, token: str, assignment: str, text: str, name: str = "a.txt") -> dict:
    resp = client.post(
        "/api/v1/submissions",
        data={"assignment_id": assignment},
        files={"file": (name, text.encode("utf-8"), "text/plain")},
        headers=_h(token),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def test_evidence_export_snapshot_immutable(client) -> None:
    """证据导出快照不可变：重复导出一致，新版本不影响旧版本快照。"""
    admin = _login(client, "admin", "ChangeMe123!")
    _, assignment = _course_assignment(client, admin)
    _policy(client, admin, "ASSIGNMENT", assignment, 300)
    student = _student(client)

    submission = _upload(client, student, assignment, LONG_TEXT)["submission"]

    first = client.get(
        f"/api/v1/submissions/{submission['id']}/evidence/export?format=json",
        headers=_h(student),
    ).json()["data"]["snapshot"]
    second = client.get(
        f"/api/v1/submissions/{submission['id']}/evidence/export?format=json",
        headers=_h(student),
    ).json()["data"]["snapshot"]
    assert first == second
    assert first["snapshot_immutable"] is True

    client.post(
        f"/api/v1/submissions/{submission['id']}/resubmit",
        files={"file": ("v2.txt", LONG_TEXT_V2.encode("utf-8"), "text/plain")},
        headers=_h(student),
    )
    third = client.get(
        f"/api/v1/submissions/{submission['id']}/evidence/export?format=json",
        headers=_h(student),
    ).json()["data"]["snapshot"]
    assert third == first


def test_process_trace_permission(client) -> None:
    """过程留痕权限：非本人不可读，本人可写可读，管理员可读。"""
    admin = _login(client, "admin", "ChangeMe123!")
    _, assignment = _course_assignment(client, admin)
    _policy(client, admin, "ASSIGNMENT", assignment, 300)
    owner = _student(client)
    other = _student(client)

    submission = _upload(client, owner, assignment, LONG_TEXT)["submission"]

    resp = client.get(f"/api/v1/submissions/{submission['id']}/process", headers=_h(other))
    assert resp.status_code == 403

    resp = client.post(
        "/api/v1/process/events",
        json={"submission_id": submission["id"], "event_type": "NOTE", "payload": "写作笔记"},
        headers=_h(owner),
    )
    assert resp.status_code == 200, resp.text

    timeline = client.get(
        f"/api/v1/submissions/{submission['id']}/process", headers=_h(owner)
    ).json()["data"]["timeline"]
    assert len(timeline) >= 1

    assert (
        client.get(
            f"/api/v1/submissions/{submission['id']}/process", headers=_h(admin)
        ).status_code
        == 200
    )


def test_policy_priority_assignment_wins(client) -> None:
    """策略优先级：assignment 覆盖 course 与 global。"""
    admin = _login(client, "admin", "ChangeMe123!")
    course, assignment = _course_assignment(client, admin)
    _policy(client, admin, "GLOBAL", None, 0)
    _policy(client, admin, "COURSE", course, 0)
    _policy(client, admin, "ASSIGNMENT", assignment, 300)
    student = _student(client)

    passed = _upload(client, student, assignment, LONG_TEXT)["submission"]
    assert passed["status"] == "ARTICLE_PASSED"  # assignment=300 生效

    _policy(client, admin, "ASSIGNMENT", assignment, 0)
    rejected = client.post(
        f"/api/v1/submissions/{passed['id']}/resubmit",
        files={"file": ("v2.txt", LONG_TEXT_V2.encode("utf-8"), "text/plain")},
        headers=_h(student),
    ).json()["data"]["submission"]
    assert rejected["status"] == "ARTICLE_REJECTED"  # assignment=0 生效


def test_mock_never_high_confidence(client) -> None:
    """Mock/降级检测不得进入高置信可疑。"""
    admin = _login(client, "admin", "ChangeMe123!")
    _, assignment = _course_assignment(client, admin)
    _policy(client, admin, "ASSIGNMENT", assignment, 300)
    student = _student(client)

    submission = _upload(client, student, assignment, LONG_TEXT)["submission"]
    evidence = client.get(
        f"/api/v1/submissions/{submission['id']}/evidence", headers=_h(student)
    ).json()["data"]
    assert evidence["route_tier"] != "HIGH_CONFIDENCE_SUSPICIOUS"
    assert evidence["abstain"] is True


def test_evidence_feature_attribution_and_localization(client) -> None:
    """证据包含特征归因（贡献值）与片段级定位（字符区间）。"""
    admin = _login(client, "admin", "ChangeMe123!")
    _, assignment = _course_assignment(client, admin)
    _policy(client, admin, "ASSIGNMENT", assignment, 300)
    student = _student(client)

    submission = _upload(client, student, assignment, LONG_TEXT)["submission"]
    evidence = client.get(
        f"/api/v1/submissions/{submission['id']}/evidence", headers=_h(student)
    ).json()["data"]

    attribution = evidence["feature_attribution"]
    assert attribution
    for feature in attribution:
        assert {"key", "score", "weight", "contribution"} <= set(feature.keys())

    paragraphs = evidence["paragraph_evidence"]
    assert paragraphs
    for item in paragraphs:
        assert len(item["char_range"]) == 2


def test_calibration_is_read_only() -> None:
    """校准建议只读：不自动改阈值。"""
    result = threshold_calibration_suggestions(
        total=100, rejected=50, manual=10, current_high_threshold=60
    )
    assert result["applied"] is False
    assert "不自动修改阈值" in result["note"]


def test_review_decide_does_not_change_threshold(client) -> None:
    """教师复核结论不自动修改策略阈值。"""
    admin = _login(client, "admin", "ChangeMe123!")
    _, assignment = _course_assignment(client, admin)
    _policy(client, admin, "ASSIGNMENT", assignment, 0)  # 必打回，便于复核
    student = _student(client)

    submission = _upload(client, student, assignment, LONG_TEXT)["submission"]
    assert submission["status"] == "ARTICLE_REJECTED"

    policies_before = client.get("/api/v1/admin/policies", headers=_h(admin)).json()["data"]
    high_before = next(
        p["high_threshold"] for p in policies_before if p["scope_id"] == assignment
    )

    review = client.post(
        "/api/v1/reviews", json={"submission_id": submission["id"]}, headers=_h(admin)
    ).json()["data"]

    resp = client.post(
        f"/api/v1/reviews/{review['review_id']}/decide",
        json={"decision": "EXCLUDE", "comment": "经人工核对为独立完成"},
        headers=_h(admin),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["decision"] == "EXCLUDE"

    policies_after = client.get("/api/v1/admin/policies", headers=_h(admin)).json()["data"]
    high_after = next(
        p["high_threshold"] for p in policies_after if p["scope_id"] == assignment
    )
    assert high_after == high_before  # 阈值未被自动修改
