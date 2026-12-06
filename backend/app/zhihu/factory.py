from __future__ import annotations

from app.core.config import Settings
from app.zhihu.base import ZhihuSearchClient
from app.zhihu.http_client import HttpZhihuSearchClient
from app.zhihu.mock import MockZhihuSearchClient


def get_zhihu_client(settings: Settings) -> ZhihuSearchClient:
    if settings.zhihu_mode == "real":
        return HttpZhihuSearchClient(settings)
    return MockZhihuSearchClient()
