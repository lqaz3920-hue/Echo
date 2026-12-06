from __future__ import annotations

import time
from collections import deque

# 单进程内存限流。适合当前单机 Demo，不等同于多实例生产限流。
_MAX_KEYS = 1024
_hits: dict[str, deque[float]] = {}


def _prune(now: float, window_seconds: int) -> None:
    for key in list(_hits):
        queue = _hits[key]
        while queue and queue[0] <= now - window_seconds:
            queue.popleft()
        if not queue:
            _hits.pop(key, None)


def check_rate_limit(key: str, limit: int, window_seconds: int) -> int:
    """返回 0 表示放行；返回正整数表示建议等待秒数。"""
    now = time.monotonic()
    if len(_hits) >= _MAX_KEYS:
        _prune(now, window_seconds)
        if len(_hits) >= _MAX_KEYS:
            _hits.pop(next(iter(_hits)), None)

    queue = _hits.setdefault(key, deque())
    while queue and queue[0] <= now - window_seconds:
        queue.popleft()

    if len(queue) >= limit:
        retry_after = int(window_seconds - (now - queue[0])) + 1
        return max(1, retry_after)

    queue.append(now)
    return 0


def clear_rate_limits() -> None:
    _hits.clear()
