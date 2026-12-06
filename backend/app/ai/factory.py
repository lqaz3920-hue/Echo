from __future__ import annotations

from app.ai.base import LLMClient
from app.ai.mock import MockLLMClient
from app.ai.openai_compatible import OpenAICompatibleLLM
from app.core.config import Settings


def get_llm_client(settings: Settings) -> LLMClient:
    if settings.llm_mode == "real":
        return OpenAICompatibleLLM(settings)
    return MockLLMClient()
