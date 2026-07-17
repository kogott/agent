"""
Prometheus 监控指标
- 对话请求计数 & 延迟
- LLM 调用监控
- 活跃会话 & 排队等待数
"""

from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from fastapi import Response
import logging

logger = logging.getLogger(__name__)


# ============================================================
# 指标定义
# ============================================================

# 对话请求
chat_requests_total = Counter(
    "chat_requests_total",
    "Total chat requests",
    ["tenant_id", "intent"],
)

chat_latency_seconds = Histogram(
    "chat_latency_seconds",
    "Chat processing latency",
    ["tenant_id"],
    buckets=[0.1, 0.25, 0.5, 1, 2, 5, 10, 30],
)

# LLM 调用
llm_requests_total = Counter(
    "llm_requests_total",
    "Total LLM API calls",
    ["model", "purpose"],
)

llm_latency_seconds = Histogram(
    "llm_latency_seconds",
    "LLM API call latency",
    ["model", "purpose"],
    buckets=[0.1, 0.5, 1, 2, 5, 10, 20],
)

# 会话状态
active_conversations_gauge = Gauge(
    "active_conversations",
    "Currently active conversations",
)

handoff_queue_size = Gauge(
    "handoff_queue_size",
    "Current handoff queue size",
)

# 系统状态
http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)

http_request_latency_seconds = Histogram(
    "http_request_latency_seconds",
    "HTTP request latency",
    ["method", "endpoint"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1, 5],
)


# ============================================================
# 指标暴露端点
# ============================================================

async def metrics_endpoint() -> Response:
    """返回 Prometheus 格式的指标数据"""
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )
