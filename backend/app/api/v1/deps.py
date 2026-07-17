"""
API v1 依赖注入
- 租户上下文获取
- 用户身份验证
- 会话管理
"""

from fastapi import Depends, HTTPException, Header, status
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as aioredis
from app.infrastructure.db import get_db
from app.infrastructure.redis import get_redis
from app.api.v1.middleware.auth import (
    get_auth_context,
    get_optional_auth,
    require_admin,
)
from typing import Annotated

# 类型别名
DBSession = Annotated[AsyncSession, Depends(get_db)]
RedisClient = Annotated[aioredis.Redis, Depends(get_redis)]


async def get_tenant_id(
    x_tenant_id: str = Header(default="default", alias="X-Tenant-ID"),
) -> str:
    """
    从 Header 获取租户ID
    注意：实际生产环境中，租户ID 应从认证上下文中获取，而非直接信任 Header
    """
    return x_tenant_id


TenantID = Annotated[str, Depends(get_tenant_id)]

# 认证依赖（从 middleware 重新导出，方便路由使用）
AuthContext = Annotated[dict, Depends(get_auth_context)]
OptionalAuth = Annotated[dict, Depends(get_optional_auth)]
AdminAuth = Annotated[dict, Depends(require_admin)]
