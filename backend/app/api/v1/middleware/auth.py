"""
认证中间件
- 统一的认证依赖注入 (JWT / API Key 双模式)
- 可选认证 (公开接口增强但不强制)
- 管理员权限校验
"""

from fastapi import Header, HTTPException, Depends, status
from typing import Annotated
from app.gateway.auth import verify_token, verify_api_key
import logging

logger = logging.getLogger(__name__)


async def get_auth_context(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> dict:
    """
    统一认证依赖 — 支持 JWT Bearer Token 和 API Key 两种方式

    Returns:
        {"tenant_id": str, "auth_method": "jwt"|"api_key", "user_id": str|None}

    Raises:
        401: 未提供任何认证凭据
        401: 凭据无效
    """
    # 优先 API Key
    if x_api_key:
        try:
            return verify_api_key(x_api_key)
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"API Key 验证异常: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API Key 验证失败",
            )

    # JWT Bearer Token
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
        try:
            payload = verify_token(token)
            return {
                "tenant_id": payload.get("tenant_id", "default"),
                "auth_method": "jwt",
                "user_id": payload.get("sub"),
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"JWT 验证异常: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="JWT Token 验证失败",
            )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="请提供认证凭据 (Authorization: Bearer <token> 或 X-API-Key: <key>)",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_optional_auth(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> dict:
    """
    可选认证 — 有凭据时验证并返回上下文，无凭据时返回匿名上下文

    适用场景：公开的聊天窗口（匿名可用，登录后获得个性化）
    """
    try:
        return await get_auth_context(
            x_api_key=x_api_key,
            authorization=authorization,
        )
    except HTTPException:
        return {
            "tenant_id": "default",
            "auth_method": "anonymous",
            "user_id": None,
        }


async def require_admin(
    auth: dict = Depends(get_auth_context),
) -> dict:
    """
    管理员权限校验 — 必须在 get_auth_context 之后调用

    TODO: 生产环境从数据库查询用户角色
    """
    # 开发阶段: API Key 认证的视为管理员
    if auth.get("auth_method") == "api_key":
        return auth

    # JWT 认证需要检查 payload 中的 role
    # TODO: 实现基于角色的权限控制
    logger.warning(f"管理员权限校验未完全实现，已放行: {auth.get('user_id')}")
    return auth


# 类型别名 — 方便路由使用
AuthContext = Annotated[dict, Depends(get_auth_context)]
OptionalAuth = Annotated[dict, Depends(get_optional_auth)]
AdminAuth = Annotated[dict, Depends(require_admin)]
