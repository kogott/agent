"""
多轮对话管理
- 会话上下文存储 (Redis)
- 滑动窗口 + 长程摘要压缩
- 实体追踪（槽位填充）
"""

import json
import logging
from dataclasses import dataclass, field
from typing import Any
from app.infrastructure.redis import get_redis
from app.llm.client import chat_completion
from app.llm.prompts import SUMMARY_PROMPT
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class DialogueContext:
    """对话上下文"""
    conversation_id: str
    messages: list[dict] = field(default_factory=list)    # 最近 N 轮消息
    entities: dict = field(default_factory=dict)            # 追踪的实体(槽位)
    summary: str = ""                                       # 长程摘要
    turn_count: int = 0                                     # 总轮数
    unresolved_turns: int = 0                               # 连续未解决轮数


class DialogueManager:
    """
    对话管理器
    - Redis 存储上下文
    - 滑动窗口 (最近 N 轮完整消息)
    - 超窗口历史压缩为摘要
    """

    def __init__(self):
        self.window_size = settings.MAX_CONTEXT_TURNS
        self.summary_trigger = settings.SUMMARY_TRIGGER_TURNS

    # ---- Redis Key ----
    @staticmethod
    def _key(conv_id: str) -> str:
        return f"dialogue:{conv_id}"

    # ---- 加载上下文 ----
    async def load(self, conversation_id: str) -> DialogueContext:
        """
        从 Redis 加载对话上下文
        """
        r = await get_redis()
        data = await r.get(self._key(conversation_id))

        if data:
            raw = json.loads(data)
            ctx = DialogueContext(
                conversation_id=conversation_id,
                messages=raw.get("messages", []),
                entities=raw.get("entities", {}),
                summary=raw.get("summary", ""),
                turn_count=raw.get("turn_count", 0),
                unresolved_turns=raw.get("unresolved_turns", 0),
            )
            logger.debug(f"加载上下文: conv={conversation_id}, turns={ctx.turn_count}")
            return ctx

        return DialogueContext(conversation_id=conversation_id)

    # ---- 保存上下文 ----
    async def save(self, ctx: DialogueContext) -> None:
        """保存对话上下文到 Redis"""
        r = await get_redis()
        data = {
            "messages": ctx.messages,
            "entities": ctx.entities,
            "summary": ctx.summary,
            "turn_count": ctx.turn_count,
            "unresolved_turns": ctx.unresolved_turns,
        }
        await r.setex(
            self._key(ctx.conversation_id),
            settings.SESSION_TTL,
            json.dumps(data, ensure_ascii=False),
        )

    # ---- 添加一轮对话 ----
    async def add_turn(
        self, ctx: DialogueContext, user_msg: str, assistant_msg: str,
        resolved: bool = True, entities: dict | None = None,
    ) -> DialogueContext:
        """
        添加一轮对话到上下文，自动触发窗口管理和摘要压缩

        Args:
            ctx: 当前上下文
            user_msg: 用户消息
            assistant_msg: AI 回复
            resolved: 本轮是否解决了用户问题
            entities: 本轮提取的新实体
        """
        ctx.turn_count += 1

        # 更新未解决轮数
        if resolved:
            ctx.unresolved_turns = 0
        else:
            ctx.unresolved_turns += 1

        # 更新实体
        if entities:
            ctx.entities.update(entities)

        # 添加消息到窗口
        ctx.messages.append({"role": "user", "content": user_msg})
        ctx.messages.append({"role": "assistant", "content": assistant_msg})

        # 窗口溢出 → 压缩旧消息为摘要
        if len(ctx.messages) > self.window_size * 2:
            overflow = ctx.messages[:-self.window_size * 2]
            ctx.messages = ctx.messages[-self.window_size * 2:]

            # 压缩溢出消息
            await self._compress(overflow, ctx)

        # 保存
        await self.save(ctx)
        return ctx

    # ---- 压缩旧消息为摘要 ----
    async def _compress(self, old_messages: list[dict], ctx: DialogueContext) -> None:
        """将溢出窗口的旧消息压缩为摘要"""
        try:
            history_text = "\n".join(
                f"[{m['role']}]: {m['content']}" for m in old_messages
            )
            prompt = SUMMARY_PROMPT.format(dialogue_history=history_text)

            response = await chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=300,
            )
            new_summary = response.choices[0].message.content.strip()

            # 合并摘要
            if ctx.summary:
                ctx.summary = f"{ctx.summary}\n{new_summary}"
            else:
                ctx.summary = new_summary

            logger.debug(f"对话压缩: 压缩 {len(old_messages)} 条消息为摘要")
        except Exception as e:
            logger.error(f"对话压缩失败: {e}")

    # ---- 构建 LLM 消息列表 ----
    def build_messages(
        self, ctx: DialogueContext, system_prompt: str, current_user_msg: str,
        knowledge_context: str = "",
    ) -> list[dict]:
        """
        构建完整的 LLM 消息列表（系统提示 + 摘要 + 历史 + 当前消息）

        Args:
            ctx: 对话上下文
            system_prompt: 系统提示词
            current_user_msg: 当前用户消息
            knowledge_context: RAG 检索到的知识内容
        """
        messages = []

        # 系统提示词（含知识上下文和对话摘要）
        sys_content = system_prompt.format(
            company_name="电商平台",
            knowledge_context=knowledge_context or "暂无相关知识库内容",
            conversation_summary=ctx.summary or "新对话",
        )
        messages.append({"role": "system", "content": sys_content})

        # 历史消息（窗口内）
        for msg in ctx.messages:
            messages.append(msg)

        # 当前用户消息
        messages.append({"role": "user", "content": current_user_msg})

        return messages

    # ---- 删除会话 ----
    async def delete(self, conversation_id: str) -> None:
        """删除会话上下文"""
        r = await get_redis()
        await r.delete(self._key(conversation_id))
        logger.debug(f"已删除会话: {conversation_id}")


# 全局单例
dialogue_manager = DialogueManager()
