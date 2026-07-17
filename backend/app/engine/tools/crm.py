"""
CRM 工具 — 用户信息查询
"""

import logging
from app.engine.tools.registry import tool_registry, ToolDefinition

logger = logging.getLogger(__name__)

# 模拟 CRM 数据
_MOCK_USERS = {
    "C1001": {"name": "张三", "phone": "138****5678", "vip_level": "金牌会员", "total_orders": 42, "total_amount": 15680.50},
    "C1002": {"name": "李四", "phone": "139****9012", "vip_level": "银牌会员", "total_orders": 15, "total_amount": 5670.00},
    "C1003": {"name": "王五", "phone": "137****3456", "vip_level": "普通会员", "total_orders": 3, "total_amount": 890.00},
}

_MOCK_ORDERS_OF_USER = {
    "C1001": [
        {"order_id": "DD20260115001", "status": "已签收", "amount": 299.00, "product": "无线蓝牙耳机", "date": "2026-01-15"},
        {"order_id": "DD20260620002", "status": "运输中", "amount": 1599.00, "product": "智能手表", "date": "2026-06-20"},
    ],
    "C1002": [
        {"order_id": "DD20260625003", "status": "待发货", "amount": 459.00, "product": "电动牙刷", "date": "2026-06-25"},
    ],
    "C1003": [
        {"order_id": "DD20260610004", "status": "已签收", "amount": 129.00, "product": "充电宝", "date": "2026-06-10"},
    ],
}


async def query_user_info(user_id: str | None = None, phone: str | None = None, tenant_id: str = "default") -> dict:
    """
    查询用户信息

    Args:
        user_id: 用户ID (如 C1001)
        phone: 手机号
        tenant_id: 租户ID
    """
    if user_id and user_id in _MOCK_USERS:
        user = _MOCK_USERS[user_id]
        orders = _MOCK_ORDERS_OF_USER.get(user_id, [])
        return {"user": user, "recent_orders": orders[:5], "order_count": len(orders)}

    if phone:
        for uid, u in _MOCK_USERS.items():
            if phone in u.get("phone", ""):
                orders = _MOCK_ORDERS_OF_USER.get(uid, [])
                return {"user": {**u, "user_id": uid}, "recent_orders": orders[:5]}

    return {"error": "未找到该用户信息", "hint": "请提供有效的用户ID或手机号"}


async def query_user_orders(user_id: str, limit: int = 10, tenant_id: str = "default") -> dict:
    """
    查询用户订单列表
    """
    orders = _MOCK_ORDERS_OF_USER.get(user_id, [])
    return {"user_id": user_id, "orders": orders[:limit], "total": len(orders)}


# 注册工具
tool_registry.register(ToolDefinition(
    name="query_user_info",
    description="根据用户ID或手机号查询用户信息，包括姓名、VIP等级、历史订单总数和消费总额",
    parameters={
        "type": "object",
        "properties": {
            "user_id": {"type": "string", "description": "用户ID，如C1001"},
            "phone": {"type": "string", "description": "用户手机号"},
        },
    },
    handler=query_user_info,
    category="crm",
))

tool_registry.register(ToolDefinition(
    name="query_user_orders",
    description="查询指定用户的订单列表，包括订单状态、金额、商品信息",
    parameters={
        "type": "object",
        "properties": {
            "user_id": {"type": "string", "description": "用户ID，如C1001"},
            "limit": {"type": "integer", "description": "返回订单数量，默认10"},
        },
        "required": ["user_id"],
    },
    handler=query_user_orders,
    category="crm",
))
