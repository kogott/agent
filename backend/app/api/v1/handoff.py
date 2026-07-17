"""
转人工 API
- POST /handoff/request    请求转人工
- GET  /handoff/queue      查看排队状态
- POST /handoff/claim      坐席接管
- POST /handoff/resolve    坐席结案
- GET  /handoff/agents     坐席列表
"""

import json
import logging
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.engine.handoff import handoff_manager, HandoffRequest
from app.api.v1.deps import TenantID, AuthContext, DBSession
from app.models.all import HumanAgent, Tenant

logger = logging.getLogger(__name__)
router = APIRouter()


class HandoffRequestModel(BaseModel):
    conversation_id: str = Field(..., description="会话ID")
    user_id: str = Field(default="", description="用户ID")
    reason: str = Field(default="用户请求转人工", description="转人工原因")
    priority: str = Field(default="normal", description="优先级: normal/urgent/critical")
    summary: str = Field(default="", description="AI生成的会话摘要")
    sentiment_score: int = Field(default=0, ge=1, le=5)


class ClaimRequest(BaseModel):
    agent_id: str = Field(..., description="坐席ID")
    conversation_id: str = Field(..., description="会话ID")


class ResolveRequest(BaseModel):
    agent_id: str = Field(..., description="坐席ID")
    conversation_id: str = Field(..., description="会话ID")
    resolution: str = Field(default="", description="处理结果备注")


# ---------------------------------------------------------------------------
# helper
# ---------------------------------------------------------------------------
async def _resolve_tenant_id(db, tenant_id: str) -> int | None:
    """Convert a string tenant_id (header) to the integer PK from the tenants table."""
    try:
        return int(tenant_id)
    except ValueError:
        pass
    result = await db.execute(
        select(Tenant.id).where(Tenant.name == tenant_id)
    )
    row = result.first()
    return row[0] if row else None


# ===================================================================
# POST /handoff/request
# ===================================================================
@router.post("/request", summary="请求转人工")
async def request_handoff(request: HandoffRequestModel, tenant_id: TenantID = "default"):
    """发起转人工申请，进入等待队列"""
    hr = HandoffRequest(
        conversation_id=request.conversation_id,
        user_id=request.user_id,
        reason=request.reason,
        priority=request.priority,
        summary=request.summary,
        sentiment_score=request.sentiment_score,
    )
    result = await handoff_manager.request_handoff(hr)
    return {
        "success": True,
        "conversation_id": request.conversation_id,
        **result,
    }


# ===================================================================
# GET /handoff/queue
# ===================================================================
@router.get("/queue", summary="查询排队状态")
async def get_queue_status(conversation_id: str = Query(...), tenant_id: TenantID = "default"):
    """查询指定会话的排队状态"""
    status = await handoff_manager.get_queue_status(conversation_id)
    if not status:
        return {"in_queue": False, "message": "该会话不在等待队列中"}
    return {"in_queue": True, **status}


# ===================================================================
# POST /handoff/claim
# ===================================================================
@router.post("/claim", summary="坐席接管")
async def claim_conversation(request: ClaimRequest, tenant_id: TenantID = "default"):
    """坐席主动接管等待中的会话"""
    result = await handoff_manager.claim_conversation(
        agent_id=request.agent_id,
        conversation_id=request.conversation_id,
    )
    return result


# ===================================================================
# POST /handoff/resolve
# ===================================================================
@router.post("/resolve", summary="坐席结案")
async def resolve_conversation(request: ResolveRequest, tenant_id: TenantID = "default"):
    """坐席处理完毕，结案"""
    result = await handoff_manager.resolve_conversation(
        agent_id=request.agent_id,
        conversation_id=request.conversation_id,
        resolution=request.resolution,
    )
    return result


# ===================================================================
# GET /handoff/agents
# ===================================================================
@router.get("/agents", summary="获取坐席列表")
async def list_agents(
    db: DBSession,
    tenant_id: TenantID = "default",
):
    """获取当前在线的坐席列表及状态"""
    int_tid = await _resolve_tenant_id(db, tenant_id)

    if int_tid is not None:
        try:
            result = await db.execute(
                select(HumanAgent)
                .where(
                    HumanAgent.tenant_id == int_tid,
                    HumanAgent.status.in_(["online", "busy"]),
                )
                .order_by(HumanAgent.status, HumanAgent.name)
            )
            agents = result.scalars().all()

            items = []
            for a in agents:
                items.append({
                    "agent_id": str(a.id),
                    "name": a.name,
                    "skills": a.skills or [],
                    "status": a.status.value if a.status else "offline",
                    "current_load": a.current_load,
                    "max_concurrent": a.max_concurrent,
                    "avg_rating": float(a.avg_rating) if a.avg_rating else 0,
                    "total_served": a.total_served,
                })

            return {"agents": items, "total": len(items)}

        except Exception as exc:
            logger.warning("DB query for agents failed, falling back to mock: %s", exc)

    # TODO: remove fallback in production
    agents = [
        {"agent_id": "agent_001", "name": "客服小王", "status": "idle", "current_conversation": None},
        {"agent_id": "agent_002", "name": "客服小李", "status": "busy", "current_conversation": "conv_abc123"},
        {"agent_id": "agent_003", "name": "客服小张", "status": "offline", "current_conversation": None},
    ]
    return {"agents": agents, "total": len(agents)}
