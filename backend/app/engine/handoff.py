"""
人机协同 — 转人工决策与管理
"""

import json
import logging
from datetime import datetime
from dataclasses import dataclass, field
from app.infrastructure.redis import get_redis
from app.infrastructure.mq import publish, STREAM_HANDOFF
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class HandoffRequest:
    """转人工请求"""
    conversation_id: str
    user_id: str
    reason: str
    priority: str = "normal"  # normal / urgent / critical
    summary: str = ""         # AI 生成的会话摘要
    sentiment_score: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class AgentStatus:
    """坐席状态"""
    agent_id: str
    name: str
    status: str = "idle"     # idle / busy / offline
    current_conversation: str | None = None
    total_handled: int = 0
    avg_response_time_ms: float = 0


class HandoffManager:
    """
    转人工管理器
    - 等待队列管理
    - 坐席分配
    - 上下文交接
    """

    QUEUE_KEY = "handoff:queue"
    AGENT_PREFIX = "handoff:agent:"

    async def request_handoff(self, request: HandoffRequest) -> dict:
        """
        发起转人工请求

        Returns:
            {"queue_position": int, "estimated_wait_seconds": int}
        """
        r = await get_redis()

        # 加入等待队列（按优先级排序的有序集合）
        priority_score = {
            "critical": 5,
            "urgent": 4,
            "normal": 2,
            "low": 1,
        }.get(request.priority, 2)

        queue_data = {
            "conversation_id": request.conversation_id,
            "user_id": request.user_id,
            "reason": request.reason,
            "priority": request.priority,
            "summary": request.summary,
            "sentiment_score": request.sentiment_score,
            "created_at": request.created_at,
        }
        # 使用 sorted set: score = priority * 1e9 + timestamp（保证优先级内 FIFO）
        score = priority_score * 1e9 + datetime.now().timestamp()
        await r.zadd(self.QUEUE_KEY, {json.dumps(queue_data, ensure_ascii=False): score})

        # 获取排队位置
        queue_size = await r.zcard(self.QUEUE_KEY)
        position = await r.zrank(self.QUEUE_KEY, json.dumps(queue_data, ensure_ascii=False))
        estimated_wait = max(0, (position or 0) * 60)  # 粗略估计每人60秒

        # 发布通知事件
        await publish(STREAM_HANDOFF, {
            "event": "new_handoff",
            "conversation_id": request.conversation_id,
            "priority": request.priority,
        })

        logger.info(f"[HANDOFF] conv={request.conversation_id}, priority={request.priority}, queue_pos={position}")

        return {
            "queue_position": (position or 0) + 1,
            "estimated_wait_seconds": estimated_wait,
            "total_queue": queue_size,
        }

    async def get_queue_status(self, conversation_id: str) -> dict | None:
        """查询指定会话的排队状态"""
        r = await get_redis()
        all_items = await r.zrange(self.QUEUE_KEY, 0, -1)
        for i, item_str in enumerate(all_items):
            item = json.loads(item_str)
            if item["conversation_id"] == conversation_id:
                return {
                    "queue_position": i + 1,
                    "total_queue": len(all_items),
                    "priority": item.get("priority", "normal"),
                    "estimated_wait_seconds": max(0, i * 60),
                }
        return None

    async def get_agent_status(self, agent_id: str) -> AgentStatus:
        """获取坐席状态"""
        r = await get_redis()
        data = await r.get(f"{self.AGENT_PREFIX}{agent_id}")
        if data:
            raw = json.loads(data)
            return AgentStatus(**raw)
        return AgentStatus(agent_id=agent_id, name=f"坐席-{agent_id}")

    async def set_agent_status(self, status: AgentStatus) -> None:
        """更新坐席状态"""
        r = await get_redis()
        await r.setex(
            f"{self.AGENT_PREFIX}{status.agent_id}",
            3600,
            json.dumps(status.__dict__, ensure_ascii=False),
        )

    async def claim_conversation(self, agent_id: str, conversation_id: str) -> dict:
        """
        坐席接管会话
        """
        r = await get_redis()

        # 从队列中移除
        all_items = await r.zrange(self.QUEUE_KEY, 0, -1)
        for item_str in all_items:
            item = json.loads(item_str)
            if item["conversation_id"] == conversation_id:
                await r.zrem(self.QUEUE_KEY, item_str)

                # 更新坐席状态
                await self.set_agent_status(AgentStatus(
                    agent_id=agent_id,
                    name=f"坐席-{agent_id}",
                    status="busy",
                    current_conversation=conversation_id,
                ))

                logger.info(f"[CLAIM] agent={agent_id} conv={conversation_id}")
                return {
                    "success": True,
                    "agent_id": agent_id,
                    "conversation_id": conversation_id,
                    "session_summary": item.get("summary", ""),
                    "user_id": item.get("user_id", ""),
                }

        return {"success": False, "error": "会话不在等待队列中"}

    async def resolve_conversation(self, agent_id: str, conversation_id: str, resolution: str = "") -> dict:
        """
        坐席结案
        """
        # 恢复坐席状态
        await self.set_agent_status(AgentStatus(
            agent_id=agent_id,
            name=f"坐席-{agent_id}",
            status="idle",
            current_conversation=None,
        ))

        logger.info(f"[RESOLVE] agent={agent_id} conv={conversation_id}")
        return {
            "success": True,
            "agent_id": agent_id,
            "conversation_id": conversation_id,
            "resolution": resolution,
            "resolved_at": datetime.now().isoformat(),
        }


# 全局单例
handoff_manager = HandoffManager()
