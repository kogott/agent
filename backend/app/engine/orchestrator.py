"""
Agent 编排器 — 核心调度引擎
流程:
  用户消息 → 上下文加载 → 意图识别 → 情感分析 →
    ├─ 重度负面 → 转人工
    └─ 正常 → [知识检索] + [工具调用判断] →
        回复生成 → 上下文更新 → 返回
"""

import time
import json
import logging
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator

from app.engine.intent import recognize_intent, IntentResult
from app.engine.dialogue import DialogueContext, dialogue_manager
from app.engine.sentiment import analyze_sentiment, SentimentResult
from app.llm.client import chat_completion
from app.llm.prompts import SYSTEM_PROMPT
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class OrchestrationResult:
    """编排结果"""
    reply: str                          # AI 回复内容
    conversation_id: str                # 会话ID
    intent: IntentResult | None = None
    sentiment: SentimentResult | None = None
    knowledge_used: bool = False        # 是否使用了知识库
    tool_calls: list[dict] | None = None  # 工具调用记录
    should_handoff: bool = False         # 是否需要转人工
    handoff_reason: str = ""             # 转人工原因
    satisfaction_score: int | None = None  # 满意度预估


class Orchestrator:
    """
    Agent 编排器
    串联意图识别、情感分析、知识检索、工具调用、回复生成
    """

    # ============================================================
    # 主流程 — 流式输出
    # ============================================================
    async def process_stream(
        self,
        user_message: str,
        conversation_id: str,
        tenant_id: str = "default",
    ) -> AsyncGenerator[dict, None]:
        """
        流式处理用户消息，逐 token 产出回复

        Yields:
            {"type": "token", "data": "..."}
            {"type": "intent", "data": {...}}
            {"type": "sentiment", "data": {...}}
            {"type": "handoff", "data": {...}}
            {"type": "done", "data": {...}}
            {"type": "error", "data": {...}}
        """
        start_time = time.time()

        try:
            # ---- Step 1: 加载对话上下文 ----
            ctx = await dialogue_manager.load(conversation_id)

            # ---- Step 2: 意图识别 ----
            intent = await recognize_intent(user_message)
            yield {"type": "intent", "data": {
                "intent": intent.intent,
                "sub_intent": intent.sub_intent,
                "confidence": intent.confidence,
                "entities": intent.entities,
            }}

            # ---- Step 3: 情感分析 ----
            sentiment = await analyze_sentiment(user_message)
            yield {"type": "sentiment", "data": {
                "score": sentiment.score,
                "emotion": sentiment.emotion,
            }}

            # 重度负面 → 转人工
            if sentiment.score >= settings.SENTIMENT_SEVERE_THRESHOLD:
                handoff_msg = "非常抱歉给您带来不好的体验，我马上为您转接人工客服，请稍候..."
                yield {"type": "handoff", "data": {"reason": f"情感重度负面 (score={sentiment.score})", "priority": "urgent"}}
                yield {"type": "token", "data": handoff_msg}
                await dialogue_manager.add_turn(ctx, user_message, handoff_msg, resolved=False)
                yield {"type": "done", "data": {
                    "reply": handoff_msg,
                    "conversation_id": conversation_id,
                    "should_handoff": True,
                    "handoff_reason": f"情感重度负面: score={sentiment.score}",
                    "elapsed_ms": (time.time() - start_time) * 1000,
                }}
                return

            # ---- Step 4: 知识检索 (RAG) ----
            knowledge_context = ""
            knowledge_used = False
            if intent.intent != "chitchat":
                from app.engine.knowledge.rag import rag_engine
                knowledge_context, _ = await rag_engine.retrieve(
                    user_message, tenant_id=tenant_id
                )
                if knowledge_context and knowledge_context != "暂无相关知识库内容":
                    knowledge_used = True

            # ---- Step 5: 工具调用判断 ----
            # Phase 3 完整实现，此处传递空 tools 列表
            tool_calls = None

            # 需要工具调用的意图
            needs_tools = intent.intent in ("transaction", "after_sales")
            # TODO: Phase 3 集成 Function Calling

            # ---- Step 6: 构建消息 & 生成回复 ----
            messages = dialogue_manager.build_messages(
                ctx=ctx,
                system_prompt=SYSTEM_PROMPT,
                current_user_msg=user_message,
                knowledge_context=knowledge_context,
            )

            # 流式生成
            stream = await chat_completion(
                messages=messages,
                temperature=0.7 if intent.intent == "chitchat" else 0.5,
                stream=True,
            )

            full_reply = ""
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    full_reply += delta.content
                    yield {"type": "token", "data": delta.content}

            # ---- Step 7: 更新上下文 ----
            resolved = self._judge_resolved(intent, full_reply)
            await dialogue_manager.add_turn(
                ctx, user_message, full_reply,
                resolved=resolved,
                entities=intent.entities,
            )

            # ---- Step 8: 判断是否需要转人工 ----
            should_handoff, handoff_reason = self._check_handoff(ctx, intent, sentiment)

            elapsed_ms = (time.time() - start_time) * 1000
            logger.info(f"[DONE] conv={conversation_id}, intent={intent.intent}/{intent.sub_intent}, "
                        f"sentiment={sentiment.score}, reply_len={len(full_reply)}, elapsed={elapsed_ms:.0f}ms")

            yield {"type": "done", "data": {
                "reply": full_reply,
                "conversation_id": conversation_id,
                "intent": intent.intent,
                "sub_intent": intent.sub_intent,
                "sentiment_score": sentiment.score,
                "knowledge_used": knowledge_used,
                "tool_calls": tool_calls,
                "should_handoff": should_handoff,
                "handoff_reason": handoff_reason,
                "elapsed_ms": elapsed_ms,
            }}

        except Exception as e:
            logger.exception(f"编排处理异常: {e}")
            yield {"type": "error", "data": {"error": str(e)}}

    # ============================================================
    # 非流式处理
    # ============================================================
    async def process(
        self,
        user_message: str,
        conversation_id: str,
        tenant_id: str = "default",
    ) -> OrchestrationResult:
        """非流式处理（供 API 或其他内部调用使用）"""
        result = OrchestrationResult(reply="", conversation_id=conversation_id)

        async for event in self.process_stream(user_message, conversation_id, tenant_id):
            if event["type"] == "token":
                result.reply += event["data"]
            elif event["type"] == "intent":
                result.intent = IntentResult(**event["data"]) if "intent" in event["data"] else None
            elif event["type"] == "sentiment":
                result.sentiment = SentimentResult(**event["data"]) if isinstance(event["data"], dict) else None
            elif event["type"] == "done":
                data = event["data"]
                result.knowledge_used = data.get("knowledge_used", False)
                result.tool_calls = data.get("tool_calls")
                result.should_handoff = data.get("should_handoff", False)
                result.handoff_reason = data.get("handoff_reason", "")

        return result

    # ============================================================
    # 辅助方法
    # ============================================================
    def _judge_resolved(self, intent: IntentResult, reply: str) -> bool:
        """判断本轮对话是否解决了用户问题"""
        # 简单的启发式判断
        unresolved_patterns = ["无法", "不能", "暂时没有", "建议联系", "转人工", "抱歉"]
        if intent.intent == "chitchat":
            return True
        # 如果回复中含无法解决的关键词，标记未解决
        if any(p in reply for p in unresolved_patterns):
            return False
        return True

    def _check_handoff(
        self,
        ctx: DialogueContext,
        intent: IntentResult,
        sentiment: SentimentResult,
    ) -> tuple[bool, str]:
        """检查是否需要转人工"""
        # 1. 连续未解决轮数超阈值
        if ctx.unresolved_turns >= settings.HANDOFF_UNRESOLVED_TURNS:
            return True, f"连续 {ctx.unresolved_turns} 轮未解决用户问题"

        # 2. 情感重度负面
        if sentiment.score >= settings.SENTIMENT_SEVERE_THRESHOLD:
            return True, f"情感重度负面: score={sentiment.score}"

        # 3. 意图置信度持续过低
        if intent.confidence < settings.HANDOFF_INTENT_CONFIDENCE_LOW:
            return True, f"意图置信度过低: {intent.confidence}"

        return False, ""


# 全局单例
orchestrator = Orchestrator()
