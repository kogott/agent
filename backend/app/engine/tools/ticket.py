"""
工单系统工具 — 创建/查询工单
"""

import hashlib
import logging
from datetime import datetime
from app.engine.tools.registry import tool_registry, ToolDefinition

logger = logging.getLogger(__name__)

# 模拟工单存储
_MOCK_TICKETS: dict[str, dict] = {}


def _generate_ticket_id() -> str:
    return "TK" + datetime.now().strftime("%Y%m%d%H%M%S") + hashlib.md5(str(datetime.now().timestamp()).encode()).hexdigest()[:4].upper()


async def create_ticket(
    title: str,
    ticket_type: str = "complaint",
    priority: str = "normal",
    description: str = "",
    user_id: str = "",
    order_id: str = "",
    tenant_id: str = "default",
) -> dict:
    """
    创建工单

    Args:
        title: 工单标题
        ticket_type: 类型 (complaint/after_sales/consultation)
        priority: 优先级 (low/normal/urgent/critical)
        description: 详细描述
        user_id: 关联用户ID
        order_id: 关联订单ID
        tenant_id: 租户ID
    """
    ticket_id = _generate_ticket_id()
    ticket = {
        "ticket_id": ticket_id,
        "title": title,
        "type": ticket_type,
        "priority": priority,
        "status": "open",
        "description": description,
        "user_id": user_id,
        "order_id": order_id,
        "created_at": datetime.now().isoformat(),
        "tenant_id": tenant_id,
    }
    _MOCK_TICKETS[ticket_id] = ticket
    logger.info(f"[TICKET] created: {ticket_id} - {title}")
    return {"ticket_id": ticket_id, "status": "open", "created_at": ticket["created_at"]}


async def query_ticket(ticket_id: str, tenant_id: str = "default") -> dict:
    """
    查询工单状态
    """
    ticket = _MOCK_TICKETS.get(ticket_id)
    if not ticket:
        return {"error": f"工单 {ticket_id} 不存在"}
    return ticket


async def list_tickets(user_id: str = "", status: str = "", tenant_id: str = "default") -> dict:
    """
    查询工单列表
    """
    tickets = list(_MOCK_TICKETS.values())
    if user_id:
        tickets = [t for t in tickets if t.get("user_id") == user_id]
    if status:
        tickets = [t for t in tickets if t.get("status") == status]
    return {"tickets": tickets, "total": len(tickets)}


# 注册工具
tool_registry.register(ToolDefinition(
    name="create_ticket",
    description="创建客服工单，用于记录用户投诉、售后申请或需人工处理的问题。创建成功后返回工单ID",
    parameters={
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "工单标题，简明描述问题"},
            "ticket_type": {"type": "string", "enum": ["complaint", "after_sales", "consultation"], "description": "工单类型"},
            "priority": {"type": "string", "enum": ["low", "normal", "urgent", "critical"], "description": "优先级"},
            "description": {"type": "string", "description": "问题详细描述"},
            "user_id": {"type": "string", "description": "关联用户ID"},
            "order_id": {"type": "string", "description": "关联订单ID"},
        },
        "required": ["title"],
    },
    handler=create_ticket,
    category="ticket",
))

tool_registry.register(ToolDefinition(
    name="query_ticket",
    description="根据工单ID查询工单的当前状态和处理详情",
    parameters={
        "type": "object",
        "properties": {
            "ticket_id": {"type": "string", "description": "工单ID"},
        },
        "required": ["ticket_id"],
    },
    handler=query_ticket,
    category="ticket",
))
