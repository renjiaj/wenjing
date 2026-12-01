"""并发压测脚本（Mock 模式）。

场景：20 并发用户，每人提交 3 次；统计成功率与 P95 上传耗时。
运行前先启动后端（建议关闭限流，避免压测被 429 干扰）：
    RATE_LIMIT_ENABLED=false APP_MASTER_KEY=<...> uvicorn app.main:app --port 8000
然后：
    python scripts/load_test.py

说明：本脚本只测量上传调用耗时，不打印任何正文/密钥。
"""

import asyncio
import os
import statistics
import time
import uuid

import httpx

BASE_URL = os.getenv("LOAD_TEST_BASE_URL", "http://127.0.0.1:8000")
CONCURRENCY = 20
SUBMITS_PER_USER = 3
PASSWORD = "Passw0rd1"
LONG_TEXT = (
    "阅读是一件需要耐心的事。有人喜欢在清晨翻开一本书，也有人习惯在深夜做笔记。"
    "不同的时间，不同的心境，读出来的味道往往并不相同。遇到晦涩的段落，我常常先跳过去，"
    "等读到后面再回过头来，很多疑问就自然而然解开了。读书笔记不必写得太工整，"
    "哪怕只是几行零散的感想，日子久了翻回去，也能看见自己走过的路。"
    "我始终觉得，读书不是为了炫耀读过多少本，而是为了让自己的想法慢慢长出筋骨。"
)


async def _login(client: httpx.AsyncClient, username: str, password: str) -> str:
    resp = await client.post(
        f"{BASE_URL}/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    return resp.json()["data"]["access_token"]


async def _prepare(client: httpx.AsyncClient) -> tuple[str, list[str]]:
    admin = await _login(client, "admin", "ChangeMe123!")
    headers = {"Authorization": f"Bearer {admin}"}
    course = await client.post(
        f"{BASE_URL}/api/v1/courses",
        json={"name": f"压测课-{uuid.uuid4().hex[:6]}"},
        headers=headers,
    )
    course_id = course.json()["data"]["id"]
    assignment = await client.post(
        f"{BASE_URL}/api/v1/assignments",
        json={"course_id": course_id, "title": "压测作业"},
        headers=headers,
    )
    assignment_id = assignment.json()["data"]["id"]
    await client.put(
        f"{BASE_URL}/api/v1/admin/policies",
        json={"scope": "ASSIGNMENT", "scope_id": assignment_id, "high_threshold": 300},
        headers=headers,
    )

    tokens: list[str] = []
    for _ in range(CONCURRENCY):
        username = f"load_{uuid.uuid4().hex[:10]}"
        await client.post(
            f"{BASE_URL}/api/v1/auth/register",
            json={"username": username, "password": PASSWORD},
        )
        tokens.append(await _login(client, username, PASSWORD))
    return assignment_id, tokens


async def _submit(client, semaphore, token: str, assignment_id: str, index: int):
    async with semaphore:
        content = f"{LONG_TEXT} 第{index}次提交记录。"
        start = time.perf_counter()
        resp = await client.post(
            f"{BASE_URL}/api/v1/submissions",
            data={"assignment_id": assignment_id},
            files={"file": (f"load_{index}.txt", content.encode("utf-8"), "text/plain")},
            headers={"Authorization": f"Bearer {token}"},
        )
        latency = (time.perf_counter() - start) * 1000
        ok = resp.status_code == 200 and resp.json().get("code") == 0
        return ok, latency


async def main() -> None:
    async with httpx.AsyncClient(timeout=120) as client:
        assignment_id, tokens = await _prepare(client)
        semaphore = asyncio.Semaphore(CONCURRENCY)
        tasks = [
            _submit(client, semaphore, token, assignment_id, index)
            for index, token in enumerate(tokens)
            for _ in range(SUBMITS_PER_USER)
        ]
        results = await asyncio.gather(*tasks)

    latencies = [latency for _, latency in results]
    successes = sum(1 for ok, _ in results if ok)
    total = len(results)
    latencies.sort()
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0.0

    print(
        {
            "concurrency": CONCURRENCY,
            "submits_per_user": SUBMITS_PER_USER,
            "total_requests": total,
            "successes": successes,
            "success_rate": round(successes / total, 4) if total else 0.0,
            "avg_ms": round(statistics.fmean(latencies), 2) if latencies else 0.0,
            "p95_ms": round(p95, 2),
        }
    )


if __name__ == "__main__":
    asyncio.run(main())
