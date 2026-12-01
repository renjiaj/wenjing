"""第5条业务闭环链路测试。

链路 A：高 AI 率打回 → 修改后通过 → 出题 → 答案通过 → COMPLETED
链路 B：答案连续 3 次不通过 → MANUAL_REVIEW
"""

import uuid

from app.services import answer_detector

LONG_TEXT = (
    "阅读是一件需要耐心的事。有人喜欢在清晨翻开一本书，也有人习惯在深夜做笔记。"
    "不同的时间，不同的心境，读出来的味道往往并不相同。遇到晦涩的段落，我常常先跳过去，"
    "等读到后面再回过头来看，很多疑问就自然而然解开了。读书笔记不必写得太工整，"
    "哪怕只是几行零散的感想，日子久了翻回去，也能看见自己走过的路。"
    "我始终觉得，读书不是为了炫耀读过多少本，而是为了让自己的想法慢慢长出筋骨。"
    "一本书读完，能记住的也许只有一两句话，但那一两句话，可能在某个时刻突然派上用场。"
    "写作也是这样，急不得，也装不出来。"
)
LONG_TEXT_V2 = LONG_TEXT + "补充说明：重提交版本增加了对环境描写的细节，便于对比。"


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _login(client, username: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["access_token"]


def _register_student(client) -> str:
    username = f"wf_{uuid.uuid4().hex[:10]}"
    resp = client.post(
        "/api/v1/auth/register", json={"username": username, "password": "Passw0rd1"}
    )
    assert resp.status_code == 200, resp.text
    return _login(client, username, "Passw0rd1")


def _setup(client, admin: str, high_threshold: float) -> tuple[str, str]:
    course = client.post(
        "/api/v1/courses", json={"name": f"写作课-{uuid.uuid4().hex[:6]}"}, headers=_h(admin)
    ).json()["data"]["id"]
    assignment = client.post(
        "/api/v1/assignments",
        json={"course_id": course, "title": "议论文写作"},
        headers=_h(admin),
    ).json()["data"]["id"]
    client.put(
        "/api/v1/admin/policies",
        json={"scope": "ASSIGNMENT", "scope_id": assignment, "high_threshold": high_threshold},
        headers=_h(admin),
    )
    return course, assignment


def _upload(client, token: str, assignment: str, text: str) -> dict:
    resp = client.post(
        "/api/v1/submissions",
        data={"assignment_id": assignment},
        files={"file": ("article.txt", text.encode("utf-8"), "text/plain")},
        headers=_h(token),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def test_chain_a_reject_then_pass_then_complete(client, monkeypatch) -> None:
    """链路A：打回→改稿通过→出题→答题通过→COMPLETED。"""
    admin = _login(client, "admin", "ChangeMe123!")
    _, assignment = _setup(client, admin, high_threshold=0)  # 0 → 必然打回
    student = _register_student(client)

    first = _upload(client, student, assignment, LONG_TEXT)
    submission_v1 = first["submission"]
    assert submission_v1["status"] == "ARTICLE_REJECTED"

    # 调整阈值，重提交后通过
    client.put(
        "/api/v1/admin/policies",
        json={"scope": "ASSIGNMENT", "scope_id": assignment, "high_threshold": 300},
        headers=_h(admin),
    )
    resp = client.post(
        f"/api/v1/submissions/{submission_v1['id']}/resubmit",
        files={"file": ("v2.txt", LONG_TEXT_V2.encode("utf-8"), "text/plain")},
        headers=_h(student),
    )
    assert resp.status_code == 200, resp.text
    submission_v2 = resp.json()["data"]["submission"]
    assert submission_v2["status"] == "ARTICLE_PASSED"
    assert submission_v2["version"] == 2

    questions = client.post(
        f"/api/v1/submissions/{submission_v2['id']}/questions/generate",
        headers=_h(student),
    ).json()["data"]
    assert len(questions) == 5
    assert sum(1 for q in questions if q["question_type"] == "SINGLE_CHOICE") == 3
    assert sum(1 for q in questions if q["question_type"] == "SHORT_ANSWER") == 2

    def fake_pass(answer_text, *, reference_answer, article_text, use_mock=True, ai_score=None):
        return {
            "ai_score": 0.1,
            "relevance": 0.9,
            "copy_ratio": 0.1,
            "length": 30,
            "passed": True,
            "reasons": [],
        }

    monkeypatch.setattr(answer_detector, "assess_answer", fake_pass)
    for question in questions:
        resp = client.post(
            f"/api/v1/questions/{question['id']}/answers",
            json={"content": "这是一个足够长度、表达清楚的示例回答，用于验证完整闭环。"},
            headers=_h(student),
        )
        assert resp.status_code == 200, resp.text

    detail = client.get(
        f"/api/v1/submissions/{submission_v2['id']}", headers=_h(student)
    ).json()["data"]
    assert detail["submission"]["status"] == "COMPLETED"


def test_chain_b_three_answers_fail_to_manual_review(client, monkeypatch) -> None:
    """链路B：答案连续 3 次不通过→MANUAL_REVIEW。"""
    admin = _login(client, "admin", "ChangeMe123!")
    _, assignment = _setup(client, admin, high_threshold=300)  # 300 → 必然通过
    student = _register_student(client)

    submission = _upload(client, student, assignment, LONG_TEXT)["submission"]
    assert submission["status"] == "ARTICLE_PASSED"

    questions = client.post(
        f"/api/v1/submissions/{submission['id']}/questions/generate",
        headers=_h(student),
    ).json()["data"]
    question = questions[0]

    def fake_fail(answer_text, *, reference_answer, article_text, use_mock=True, ai_score=None):
        return {
            "ai_score": 0.9,
            "relevance": 0.2,
            "copy_ratio": 0.8,
            "length": 30,
            "passed": False,
            "reasons": ["答案 AI 率偏高"],
        }

    monkeypatch.setattr(answer_detector, "assess_answer", fake_fail)
    last_status = None
    for _ in range(3):
        resp = client.post(
            f"/api/v1/questions/{question['id']}/answers",
            json={"content": "这是连续失败的示例回答，用于验证转人工复核的链路。"},
            headers=_h(student),
        )
        assert resp.status_code == 200, resp.text
        last_status = resp.json()["data"]["submission_status"]

    assert last_status == "MANUAL_REVIEW"
    detail = client.get(
        f"/api/v1/submissions/{submission['id']}", headers=_h(student)
    ).json()["data"]
    assert detail["submission"]["status"] == "MANUAL_REVIEW"
