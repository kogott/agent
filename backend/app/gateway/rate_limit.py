"""
限流模块 — Redis 滑动窗口算法
"""

import time
import logging
from app.infrastructure.redis import get_redis
from app.config import get_settings
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)
settings = get_settings()


class RateLimiter:
    """滑动窗口限流器"""

    def __init__(self):
        self.max_requests = settings.RATE_LIMIT_PER_SECOND
        self.window_seconds = settings.RATE_LIMIT_WINDOW

    async def check(self, tenant_id: str = "default", limit: int | None = None) -> bool:
        """
        检查是否超过限流阈值

        Args:
            tenant_id: 租户ID
            limit: 自定义限制（覆盖默认）

        Returns:
            True = 允许通过, False = 限流拦截
        """
        try:
            r = await get_redis()
            key = f"rate_limit:{tenant_id}"
            now = time.time()
            window_start = now - self.window_seconds

            max_req = limit or self.max_requests

            # 使用 Redis pipeline 保证原子性
            async with r.pipeline() as pipe:
                # 移除窗口外的请求记录
                await pipe.zremrangebyscore(key, 0, window_start)
                # 统计窗口内请求数
                await pipe.zcard(key)
                # 添加当前请求
                await pipe.zadd(key, {str(now): now})
                # 设置过期时间
                await pipe.expire(key, self.window_seconds + 1)
                results = await pipe.execute()

            current_count = results[1]

            if current_count >= max_req:
                logger.warning(f"[RATE_LIMIT] tenant={tenant_id}, count={current_count}/{max_req}")
                return False

            return True

        except Exception as e:
            logger.error(f"限流检查异常: {e}")
            return True  # 降级：Redis 不可用时放行


# 全局单例
rate_limiter = RateLimiter()


async def require_rate_limit(tenant_id: str) -> None:
    """FastAPI 依赖 — 限流检查"""
    allowed = await rate_limiter.check(tenant_id)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="请求过于频繁，请稍后重试",
            headers={"Retry-After": str(settings.RATE_LIMIT_WINDOW)},
        )
