"""
对话 API — 核心接口（集成 Agent 编排器）
- POST /chat/send    发送消息（SSE流式返回，全流程编排）
- GET /chat/history  获取历史消息
- DELETE /chat/{conv_id}  删除会话
"""

import json
import uuid
import logging
from fastapi import APIRouter, Body, Query, Depends
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel, Field
from app.engine.orchestrator import orchestrator
from app.api.v1.deps import TenantID, OptionalAuth
from app.gateway.rate_limit import require_rate_limit
from typing import AsyncGenerator

logger = logging.getLogger(__name__)
router = APIRouter()


# ============================================================
# 请求/响应模型
# ============================================================

class ChatRequest(BaseModel):
    """对话请求"""
    message: str = Field(..., description="用户消息", min_length=1, max_length=2000)
    conversation_id: str | None = Field(None, description="会话ID（新会话为空或传null）")
    channel: str = Field(default="web", description="渠道: web / app")


class ChatResponse(BaseModel):
    """对话响应（非流式）"""
    conversation_id: str
    reply: str
    intent: str | None = None
    sub_intent: str | None = None
    sentiment_score: int | None = None
    knowledge_used: bool = False
    tool_calls: list | None = None
    should_handoff: bool = False
    handoff_reason: str = ""


# ============================================================
# 接口实现
# ============================================================

@router.post("/send", summary="发送消息（全流程编排）")
async def chat_send(
    auth: OptionalAuth,
    request: ChatRequest = Body(...),
    tenant_id: TenantID = "default",
    _rate: None = Depends(require_rate_limit),
):
    """
    发送用户消息，经过完整的 Agent 编排流程：

    1. 意图识别（规则+LLM混合）
    2. 情感分析（1-5级评分）
    3. 知识库检索（RAG + Milvus混合检索）
    4. 工具调用判断（Function Calling）
    5. 流式生成回复（SSE）

    事件类型:
    - `intent`: 意图识别结果
    - `sentiment`: 情感分析结果
    - `token`: 回复文本片段（流式）
    - `tool_call`: 工具调用
    - `handoff`: 转人工通知
    - `done`: 对话完成（含元数据）
    - `error`: 异常信息
    """
    conv_id = request.conversation_id or f"conv_{uuid.uuid4().hex[:12]}"

    logger.info(f"[MSG] [{tenant_id}] conv={conv_id}, msg='{request.message[:50]}...', channel={request.channel}")

    async def event_stream() -> AsyncGenerator[dict, None]:
        try:
            async for event in orchestrator.process_stream(
                user_message=request.message,
                conversation_id=conv_id,
                tenant_id=tenant_id,
            ):
                # 将编排器输出转为 SSE 标准格式 (event + data)
                event_type = event.get("type", "message")
                payload = event.get("data", "")
                yield {
                    "event": event_type,
                    "data": json.dumps(payload, ensure_ascii=False) if not isinstance(payload, str) else payload,
                }
        except Exception as e:
            logger.exception(f"对话处理异常: {e}")
            yield {
                "event": "error",
                "data": json.dumps({"error": f"处理失败: {str(e)}"}, ensure_ascii=False),
            }

    return EventSourceResponse(event_stream())


@router.get("/history/{conversation_id}", summary="获取历史消息")
async def get_history(
    conversation_id: str,
    tenant_id: TenantID = "default",
    limit: int = Query(50, ge=1, le=200),
):
    """
    获取指定会话的历史消息
    """
    from app.engine.dialogue import dialogue_manager
    ctx = await dialogue_manager.load(conversation_id)

    # 格式化历史消息
    messages = []
    for i, msg in enumerate(ctx.messages):
        messages.append({
            "id": f"{conversation_id}_{i}",
            "role": msg["role"],
            "content": msg["content"],
        })

    return {
        "conversation_id": conversation_id,
        "messages": messages[-limit:],
        "turn_count": ctx.turn_count,
        "summary": ctx.summary,
        "entities": ctx.entities,
    }


@router.delete("/{conversation_id}", summary="删除会话")
async def delete_conversation(conversation_id: str):
    """清除会话上下文"""
    from app.engine.dialogue import dialogue_manager
    await dialogue_manager.delete(conversation_id)
    return {"success": True, "conversation_id": conversation_id}
