"""
请求链路追踪中间件（纯 ASGI 中间件）
- 为每个请求生成 X-Request-ID
- 注入到日志上下文
- 响应头返回 X-Request-ID

注意：使用纯 ASGI 中间件而非 BaseHTTPMiddleware，避免缓冲/损坏
FileResponse 和 StaticFiles 的响应体。BaseHTTPMiddleware 会在 ASGI 层面
收集响应体块再重建 Response，这对于大型 JS/CSS 静态文件可能导致
内容截断或 Content-Type 丢失。
"""

import uuid
import logging
import contextvars
from starlette.types import ASGIApp, Scope, Receive, Send

logger = logging.getLogger(__name__)

# 协程安全的请求 ID 上下文
request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default="-"
)


def get_request_id() -> str:
    """获取当前请求的 correlation ID"""
    return request_id_var.get()


class TracingMiddleware:
    """请求链路追踪中间件 — 纯 ASGI 实现，不缓冲响应体"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # 仅处理 HTTP 和 WebSocket 请求
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        # 从请求头读取或生成新的 Request ID
        headers = dict(scope.get("headers", []))
        raw_id = headers.get(b"x-request-id")
        if raw_id is not None:
            request_id = raw_id.decode("latin-1") if isinstance(raw_id, bytes) else raw_id
        else:
            request_id = str(uuid.uuid4())[:8]

        request_id_var.set(request_id)

        # 通过 send wrapper 在响应头阶段注入 X-Request-ID
        # 不缓冲响应体 — 直接透传所有 send 消息
        async def send_wrapper(message: dict) -> None:
            if message["type"] == "http.response.start":
                # 在响应起始消息中追加 X-Request-ID 头
                existing_headers = message.get("headers", [])
                # 转换为 list of tuples 以便追加
                headers_list = list(existing_headers)
                headers_list.append((b"x-request-id", request_id.encode("latin-1")))
                message = {**message, "headers": headers_list}
            await send(message)

        await self.app(scope, receive, send_wrapper)
