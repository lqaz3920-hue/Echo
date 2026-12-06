from __future__ import annotations

from app.ai.base import LLMClient
from app.ai.prompts import (
    EXPRESSION_PROMPT_VERSION,
    HYPOTHESIS_PROMPT_VERSION,
    PROMPT_VERSION,
    SHARE_DRAFT_PROMPT_VERSION,
)
from app.ai.schemas import (
    ExpressionFeedback,
    ExpressionPoint,
    ExpressionResult,
    ExtractionItem,
    ExtractionResult,
    HypothesisGenerationItem,
    HypothesisResult,
    ShareDraftResult,
)


def _first_sentence(text: str) -> str | None:
    normalized = " ".join(text.split())
    if not normalized:
        return None
    for index, char in enumerate(normalized):
        if char in "。！？!?；;":
            candidate = normalized[: index + 1].strip()
            return candidate or None
    return normalized[:160]


def _short(text: str, limit: int = 120) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


class MockLLMClient(LLMClient):
    """本地演示实现。

    不调用模型，不发送任何内容到第三方。结果必须由前端明确标注为 Mock。
    """

    async def extract(self, narrative: str) -> ExtractionResult:
        excerpt = _first_sentence(narrative)
        items = [
            ExtractionItem(
                category="fact",
                text=(
                    "你在叙述中写到：「"
                    + _short(excerpt or "（没有可引用的句子）")
                    + "」。这是目前文本里可以直接回看的经过，而不是对对方想法的确认。"
                ),
                source_excerpt=excerpt,
            ),
            ExtractionItem(
                category="inference",
                text=(
                    "你可能在猜测对方的想法或动机。可以把具体猜测改写成“我猜测……”，"
                    "再检查是否还存在其他解释。"
                ),
            ),
            ExtractionItem(
                category="expectation",
                text=(
                    "你可能希望得到某种回应或关系状态。可以进一步写下："
                    "我真正希望对方做什么、说什么，或者如何改约？"
                ),
            ),
            ExtractionItem(
                category="unknown",
                text=(
                    "对方当时的想法、你不在场时发生了什么，以及接下来会怎样，"
                    "在现有叙述里仍然缺少信息。"
                ),
            ),
        ]
        return ExtractionResult(
            items=items,
            provider="local-mock",
            model="mock-rules-v1",
            mode="mock",
            is_ai_generated=False,
            label="演示模式 · Mock 生成，非真实模型",
            prompt_version=PROMPT_VERSION,
        )

    async def generate_hypotheses(
        self, narrative: str, analysis_context: str | None = None
    ) -> HypothesisResult:
        items = [
            HypothesisGenerationItem(
                name="当时出现了你不知道的压力",
                description=(
                    "对方在约定前后可能遇到了临时压力或突发安排，"
                    "导致原本的见面无法继续。"
                ),
                why_compatible=(
                    "叙述只说明“临时有事”，并没有说明具体原因；"
                    "这个解释与已有信息并不冲突。"
                ),
                missing_info="对方当天具体发生了什么、当时如何安排时间。",
                gentle_question="如果你愿意，可以方便说说当时的情况吗？",
            ),
            HypothesisGenerationItem(
                name="对这次见面的重视程度不同",
                description=(
                    "你们对这次见面的重要程度或期待可能不同，"
                    "对方的选择让这个差异显现出来。"
                ),
                why_compatible=(
                    "叙述中有取消和失落，但没有双方对这次见面的期待说明。"
                ),
                missing_info="双方各自如何理解这次见面、是否愿意改约。",
                gentle_question="这次见面对你来说意味着什么？你希望我们下次怎么安排？",
            ),
            HypothesisGenerationItem(
                name="沟通方式出现错位",
                description=(
                    "双方可能都在意这段关系，但表达和接收信息的方式不同，"
                    "导致取消被理解成冷淡或不在意。"
                ),
                why_compatible=(
                    "叙述同时包含事实和“不太在意”的猜测，"
                    "说明信息可能没有被完整表达。"
                ),
                missing_info="对方取消时的表达方式、你当时最希望听到什么。",
                gentle_question="如果我们下次遇到变动，你希望我用什么方式告诉你？",
            ),
        ]
        return HypothesisResult(
            items=items,
            provider="local-mock",
            model="mock-rules-v1",
            mode="mock",
            is_ai_generated=False,
            label="演示模式 · Mock 生成，非真实模型",
            prompt_version=HYPOTHESIS_PROMPT_VERSION,
        )

    async def draft_share(
        self, narrative: str, analysis_context: str | None = None
    ) -> ShareDraftResult:
        excerpt = _first_sentence(narrative)
        memory = (
            "我记得：" + _short(excerpt)
            if excerpt
            else "我记得的经过还没有整理出来。"
        )
        return ShareDraftResult(
            memory=memory,
            known_info="当时我知道的：这件事发生前，我们有一个约定。",
            feelings="我的感受：我有些失落，也有些不确定该怎么继续问。",
            hope="我希望：如果方便的话，你能告诉我当时的情况，或者我们可以再约一个时间。",
            provider="local-mock",
            model="mock-rules-v1",
            mode="mock",
            is_ai_generated=False,
            label="演示模式 · Mock 分享草稿，非真实模型",
            prompt_version=SHARE_DRAFT_PROMPT_VERSION,
        )

    async def check_expression(
        self,
        narrative: str,
        draft: str,
        hypotheses: list[str],
        analysis_context: str | None = None,
    ) -> ExpressionResult:
        points: list[ExpressionPoint] = []
        quote = draft.strip()[:120] or None

        accusation_words = ("总是", "从不", "就是", "肯定", "一定", "根本")
        if any(word in draft for word in accusation_words):
            points.append(
                ExpressionPoint(
                    topic="accusation",
                    quote=quote,
                    observation=(
                        "草稿里出现了概括性或读心式的判断，"
                        "容易让对方先进入防御，而不是听见你的感受。"
                    ),
                    suggestion="把“你总是/你就是”改成具体行为和你自己的感受。",
                )
            )

        if "我" not in draft:
            points.append(
                ExpressionPoint(
                    topic="feelings_expectations",
                    quote=quote,
                    observation=(
                        "草稿主要在描述对方，自己的感受和期待不够清楚，"
                        "对方可能不知道你真正希望什么。"
                    ),
                    suggestion="补一句“我感到……，我希望……”。",
                )
            )

        if not any(word in draft for word in ("吗", "？", "?", "能不能", "是否", "方便")):
            points.append(
                ExpressionPoint(
                    topic="other_space",
                    quote=quote,
                    observation=(
                        "草稿没有明显给对方解释、拒绝或改期的空间，"
                        "容易被理解成要求立刻回应。"
                    ),
                    suggestion="可以加一句询问对方是否方便说明或另约时间。",
                )
            )

        if any(word in draft for word in ("你", "对方")) and "我猜" not in draft:
            points.append(
                ExpressionPoint(
                    topic="fact_inference",
                    quote=quote,
                    observation=(
                        "草稿里可能把对对方想法的推测写成了事实；"
                        "建议明确标出“我猜/我感到”，并保留不确定性。"
                    ),
                    suggestion="把断言改成“我当时的理解是……，但我不确定”。",
                )
            )

        for name in hypotheses[:3]:
            points.append(
                ExpressionPoint(
                    topic="hypothesis_risk",
                    hypothesis_name=name,
                    observation=(
                        f"在“{name}”这个假设下，这句话可能让对方觉得"
                        "已经被下结论，从而不愿意继续解释。"
                    ),
                    suggestion="先说明这是你的感受和猜测，再提出一个可回答的问题。",
                )
            )

        feedback = ExpressionFeedback(
            summary=(
                "这是一次表达练习，不是对错判断。"
                "可以试着把事实、感受、期待和给对方的空间分开说。"
            ),
            points=points,
            rewrite_suggestion=(
                "我感到有些失落，因为我期待这次见面。"
                "如果你愿意，可以告诉我当时发生了什么，"
                "或者我们一起看看能不能另约一个时间。"
            ),
        )
        return ExpressionResult(
            feedback=feedback,
            provider="local-mock",
            model="mock-rules-v1",
            mode="mock",
            is_ai_generated=False,
            label="演示模式 · Mock 生成，非真实模型",
            prompt_version=EXPRESSION_PROMPT_VERSION,
        )
