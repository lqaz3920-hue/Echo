from __future__ import annotations

from abc import ABC, abstractmethod

from app.ai.schemas import (
    ExpressionResult,
    ExtractionResult,
    HypothesisResult,
    ShareDraftResult,
)


class LLMClient(ABC):
    """模型适配器接口。真实实现与 Mock 实现都只返回结构化结果。"""

    @abstractmethod
    async def extract(self, narrative: str) -> ExtractionResult:
        raise NotImplementedError

    @abstractmethod
    async def generate_hypotheses(
        self, narrative: str, analysis_context: str | None = None
    ) -> HypothesisResult:
        raise NotImplementedError

    @abstractmethod
    async def check_expression(
        self,
        narrative: str,
        draft: str,
        hypotheses: list[str],
        analysis_context: str | None = None,
    ) -> ExpressionResult:
        raise NotImplementedError

    @abstractmethod
    async def draft_share(
        self, narrative: str, analysis_context: str | None = None
    ) -> ShareDraftResult:
        raise NotImplementedError
