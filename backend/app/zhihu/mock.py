from __future__ import annotations

from app.zhihu.base import ZhihuSearchClient
from app.zhihu.schemas import ZhihuSearchItem, ZhihuSearchResult


class MockZhihuSearchClient(ZhihuSearchClient):
    async def search(self, query: str, count: int) -> ZhihuSearchResult:
        items = [
            ZhihuSearchItem(
                title="Mock 示例：当朋友临时取消约定（非真实知乎内容）",
                author="模拟作者",
                url=None,
                summary=(
                    "这是本地 Mock 搜索结果的摘要，用于演示界面。"
                    "它不代表知乎上的真实内容，也没有可打开的真实链接。"
                ),
                content_type="MockArticle",
                vote_up_count=0,
                authority_level=None,
            ),
            ZhihuSearchItem(
                title="Mock 示例：如何区分事实和推测（非真实知乎内容）",
                author="模拟作者",
                url=None,
                summary=(
                    "Mock 数据仅用于检查页面布局、无结果提示和来源说明。"
                    "真实搜索需要配置服务端 Access Secret。"
                ),
                content_type="MockAnswer",
                vote_up_count=0,
                authority_level=None,
            ),
        ]
        return ZhihuSearchResult(
            items=items[: max(0, min(count, len(items)))],
            mode="mock",
            provider="local-mock",
            label="Mock 搜索结果 · 非真实知乎内容",
        )
