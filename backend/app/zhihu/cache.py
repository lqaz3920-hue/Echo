from __future__ import annotations

import time

from app.zhihu.schemas import ZhihuSearchResult

_MAX_CACHE_ENTRIES = 256
_cache: dict[str, tuple[float, ZhihuSearchResult]] = {}


def _prune(now: float) -> None:
    expired = [key for key, (expires_at, _) in _cache.items() if expires_at <= now]
    for key in expired:
        _cache.pop(key, None)
    while len(_cache) >= _MAX_CACHE_ENTRIES:
        oldest_key = min(_cache, key=lambda key: _cache[key][0])
        _cache.pop(oldest_key, None)


def get_cached(key: str) -> ZhihuSearchResult | None:
    entry = _cache.get(key)
    if entry is None:
        return None
    expires_at, result = entry
    if expires_at <= time.monotonic():
        _cache.pop(key, None)
        return None
    return result.model_copy(update={"from_cache": True})


def set_cached(key: str, result: ZhihuSearchResult, ttl_seconds: int) -> None:
    if ttl_seconds <= 0:
        return
    now = time.monotonic()
    _prune(now)
    _cache[key] = (now + ttl_seconds, result)


def clear_cache() -> None:
    _cache.clear()
