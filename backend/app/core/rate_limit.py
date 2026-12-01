"""内存限流（滑动窗口）。生产可替换为 Redis，本阶段不引入新依赖。"""

import time
from collections import defaultdict, deque

from app.core.config import settings
from app.core.errors import AppException, ErrorCode

_enabled: bool = bool(settings.RATE_LIMIT_ENABLED)
_buckets: dict[str, deque[float]] = defaultdict(deque)


def reset() -> None:
    """清空计数（测试用）。"""
    _buckets.clear()


def check_rate(scope: str, key: str, *, limit: int, window: int = 60) -> None:
    """在 window 秒内超过 limit 次则抛出 429。"""
    if not _enabled:
        return
    now = time.time()
    bucket = _buckets[f"{scope}:{key}"]
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    if len(bucket) >= limit:
        retry = max(1, int(window - (now - bucket[0])))
        raise AppException(
            f"请求过于频繁，请 {retry} 秒后重试", ErrorCode.RATE_LIMITED, 429
        )
    bucket.append(now)
