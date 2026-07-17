"""
支付退款工具
"""

import logging
from datetime import datetime
import hashlib
import random
from app.engine.tools.registry import tool_registry, ToolDefinition

logger = logging.getLogger(__name__)


# 模拟支付状态
async def query_payment(order_id: str, tenant_id: str = "default") -> dict:
    """
    查询订单支付状态
    """
    # 模拟支付信息
    seed = sum(ord(c) for c in order_id)
    random.seed(seed)

    statuses = ["已支付", "已支付", "已支付", "已支付", "待支付", "已退款"]
    payments = ["微信支付", "支付宝", "银行卡"]
    status = statuses[seed % len(statuses)]

    result = {
        "order_id": order_id,
        "payment_status": status,
        "amount": round(random.uniform(29, 2999), 2),
        "payment_method": random.choice(payments),
        "paid_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status == "已支付" else None,
    }

    if status == "已退款":
        result["refund_amount"] = result["amount"]
        result["refund_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        result["refund_method"] = "原路返回"

    return result


async def request_refund(
    order_id: str,
    reason: str = "",
    amount: float | None = None,
    tenant_id: str = "default",
) -> dict:
    """
    申请退款

    Args:
        order_id: 订单号
        reason: 退款原因
        amount: 退款金额（None表示全额）
        tenant_id: 租户ID
    """
    # 先查支付状态
    payment_info = await query_payment(order_id, tenant_id)

    if payment_info["payment_status"] == "已退款":
        return {"success": False, "error": "该订单已退款，无需重复申请"}

    if payment_info["payment_status"] == "待支付":
        return {"success": False, "error": "该订单尚未支付，无法退款"}

    refund_id = "RF" + datetime.now().strftime("%Y%m%d%H%M%S") + hashlib.md5(order_id.encode()).hexdigest()[:4].upper()
    refund_amount = amount if amount else payment_info["amount"]

    result = {
        "success": True,
        "refund_id": refund_id,
        "order_id": order_id,
        "refund_amount": refund_amount,
        "reason": reason or "用户申请退款",
        "status": "processing",
        "estimated_refund_time": "3-7个工作日",
        "created_at": datetime.now().isoformat(),
    }
    logger.info(f"[REFUND] id={refund_id}, order={order_id}, amount={refund_amount}")
    return result


async def query_refund(refund_id: str, tenant_id: str = "default") -> dict:
    """
    查询退款进度
    """
    # 模拟退款状态
    return {
        "refund_id": refund_id,
        "status": "processing",
        "progress": "退款处理中，预计3-7个工作日到账",
        "refund_method": "原路返回",
    }


# 注册工具
tool_registry.register(ToolDefinition(
    name="query_payment",
    description="根据订单号查询支付状态、支付金额和支付方式",
    parameters={
        "type": "object",
        "properties": {
            "order_id": {"type": "string", "description": "订单号，如DD20260115001"},
        },
        "required": ["order_id"],
    },
    handler=query_payment,
    category="payment",
))

tool_registry.register(ToolDefinition(
    name="request_refund",
    description="为已支付的订单申请退款。大额退款（>500元）需要人工审核",
    parameters={
        "type": "object",
        "properties": {
            "order_id": {"type": "string", "description": "订单号"},
            "reason": {"type": "string", "description": "退款原因"},
            "amount": {"type": "number", "description": "退款金额，不填默认全额退款"},
        },
        "required": ["order_id"],
    },
    handler=request_refund,
    require_human_approval=True,  # 大额退款需人工审核
    category="payment",
))

tool_registry.register(ToolDefinition(
    name="query_refund",
    description="查询退款进度状态",
    parameters={
        "type": "object",
        "properties": {
            "refund_id": {"type": "string", "description": "退款单号"},
        },
        "required": ["refund_id"],
    },
    handler=query_refund,
    category="payment",
))
