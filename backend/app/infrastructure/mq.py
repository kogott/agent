"""
消息队列 — 基于 Redis Streams
- 异步任务投递（知识库入库、工单创建等）
- 事件通知（转人工通知、满意度调查）
"""

from app.infrastructure.redis import get_redis
import json
import logging
from typing import Any

logger = logging.getLogger(__name__)

# 默认流名称
STREAM_TOOL_CALLS = "stream:tool_calls"      # 工具调用记录
STREAM_HANDOFF = "stream:handoff"             # 转人工通知
STREAM_KNOWLEDGE_INGEST = "stream:knowledge"   # 知识入库任务


async def publish(stream: str, message: dict[str, Any], max_len: int = 10000) -> str:
    """向 Redis Stream 发布消息"""
    r = await get_redis()
    msg_id = await r.xadd(stream, message, maxlen=max_len)
    logger.debug(f"消息已发布: stream={stream}, id={msg_id}")
    return msg_id


async def consume_group(
    stream: str,
    group: str,
    consumer: str,
    batch_size: int = 10,
    block_ms: int = 5000,
) -> list[dict]:
    """消费者组模式消费消息"""
    r = await get_redis()
    try:
        await r.xgroup_create(stream, group, id="0", mkstream=True)
    except Exception:
        pass  # 消费组已存在

    messages = []
    results = await r.xreadgroup(group, consumer, {stream: ">"}, count=batch_size, block=block_ms)
    for _stream, entries in results:
        for msg_id, fields in entries:
            messages.append({"id": msg_id, **fields})
            await r.xack(stream, group, msg_id)
    return messages
