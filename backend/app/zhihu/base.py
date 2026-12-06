from __future__ import annotations

from abc import ABC, abstractmethod

from app.zhihu.schemas import ZhihuSearchResult


class ZhihuSearchClient(ABC):
    @abstractmethod
    async def search(self, query: str, count: int) -> ZhihuSearchResult:
        raise NotImplementedError
