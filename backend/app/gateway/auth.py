"""
鉴权模块 — JWT + API Key 双模式
"""

import time
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Header, HTTPException, status
from app.config import get_settings

settings = get_settings()

# JWT 配置 — 从环境变量读取
def _get_secret_key() -> str:
    key = settings.SECRET_KEY
    if not key:
        raise RuntimeError(
            "SECRET_KEY 未设置！请在 .env 文件或环境变量中配置 SECRET_KEY。\n"
            "生成方式: python -c \"import secrets; print(secrets.token_urlsafe(32))\""
        )
    return key

ALGORITHM = settings.JWT_ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.JWT_EXPIRE_MINUTES

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """创建 JWT Access Token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    return jwt.encode(to_encode, _get_secret_key(), algorithm=ALGORITHM)


def verify_token(token: str) -> dict:
    """验证 JWT Token"""
    try:
        payload = jwt.decode(token, _get_secret_key(), algorithms=[ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的认证令牌")


def verify_api_key(api_key: str) -> dict:
    """验证 API Key（从数据库/Redis 校验）"""
    # 生产环境应从数据库验证 API Key 并获取租户/权限信息
    # 开发环境 fallback：接受通过环境变量预设的 API Key
    import os
    valid_keys_str = os.getenv("VALID_API_KEYS", "")
    valid_keys = set(k.strip() for k in valid_keys_str.split(",") if k.strip())

    if not valid_keys:
        # 无预设 key 时拒绝所有请求（安全优先）
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key 验证服务未配置",
        )

    if api_key not in valid_keys:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的 API Key",
        )

    return {"tenant_id": "default", "auth_method": "api_key"}


def hash_password(password: str) -> str:
    """密码哈希"""
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """验证密码"""
    return pwd_context.verify(plain, hashed)
