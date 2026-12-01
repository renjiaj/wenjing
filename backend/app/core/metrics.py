"""轻量指标计数（内存）。请求数与 LLM 失败数在此累计，其余指标由 /metrics 从数据库聚合。"""

import threading
from collections import Counter

_lock = threading.Lock()
_requests_total = 0
_requests_by_status: Counter = Counter()
_llm_failures = 0


def record_request(status_code: int) -> None:
    global _requests_total
    with _lock:
        _requests_total += 1
        _requests_by_status[str(status_code)] += 1


def record_llm_failure() -> None:
    global _llm_failures
    with _lock:
        _llm_failures += 1


def snapshot() -> dict:
    with _lock:
        return {
            "requests_total": _requests_total,
            "requests_by_status": dict(_requests_by_status),
            "llm_failures": _llm_failures,
        }
