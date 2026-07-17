"""
物流查询工具
"""

import logging
from datetime import datetime, timedelta
import random
from app.engine.tools.registry import tool_registry, ToolDefinition

logger = logging.getLogger(__name__)

# 模拟物流公司
_CARRIERS = ["顺丰速运", "中通快递", "圆通速递", "韵达快递", "京东物流"]

# 模拟物流状态
_STATUS_MAP = {
    "pending": "待揽收",
    "picked_up": "已揽收",
    "in_transit": "运输中",
    "out_for_delivery": "派送中",
    "delivered": "已签收",
}

# 生成模拟物流轨迹
def _generate_track(order_id: str) -> dict:
    seed = sum(ord(c) for c in order_id)
    random.seed(seed)

    carrier = random.choice(_CARRIERS)
    now = datetime.now()
    steps = [
        {"time": (now - timedelta(days=3)).strftime("%Y-%m-%d %H:%M"), "status": "已揽收", "location": "深圳集散中心"},
        {"time": (now - timedelta(days=2)).strftime("%Y-%m-%d %H:%M"), "status": "运输中", "location": "广州中转站"},
        {"time": (now - timedelta(days=1, hours=6)).strftime("%Y-%m-%d %H:%M"), "status": "到达目的地", "location": random.choice(["北京分拨中心", "上海分拨中心", "杭州分拨中心"])},
        {"time": (now - timedelta(hours=4)).strftime("%Y-%m-%d %H:%M"), "status": "派送中", "location": "派送员正在为您派送"},
    ]

    # 部分订单已签收
    if seed % 3 == 0:
        steps.append({"time": (now - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M"), "status": "已签收", "location": "本人签收"})

    current_status = steps[-1]["status"]
    estimated_delivery = (now + timedelta(days=1)).strftime("%Y-%m-%d") if current_status != "已签收" else "已送达"

    return {
        "order_id": order_id,
        "carrier": carrier,
        "tracking_number": f"SF{random.randint(10000000, 99999999)}",
        "current_status": current_status,
        "estimated_delivery": estimated_delivery,
        "tracking_steps": steps,
    }


async def query_logistics(order_id: str, tenant_id: str = "default") -> dict:
    """
    查询订单物流信息

    Args:
        order_id: 订单号
        tenant_id: 租户ID
    """
    return _generate_track(order_id)


# 注册工具
tool_registry.register(ToolDefinition(
    name="query_logistics",
    description="根据订单号查询物流轨迹和当前配送状态。返回承运商、运单号、物流步骤详情和预计送达时间",
    parameters={
        "type": "object",
        "properties": {
            "order_id": {"type": "string", "description": "订单号，如DD20260115001"},
        },
        "required": ["order_id"],
    },
    handler=query_logistics,
    category="logistics",
))
