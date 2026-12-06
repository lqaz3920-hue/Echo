from __future__ import annotations

import logging


def configure_logging(level: str = "INFO") -> None:
    """配置基础日志。

    只记录请求路径、状态码、耗时和请求 ID，不记录请求体、私人叙述或密钥。
    """
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    # 避免 HTTP 客户端把完整 URL（未来可能含查询词）写进日志。
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
