"""
Redis 连接管理 + 缓存 Key 规范
- 会话状态 │ 热点知识 │ 意图分类 │ 限流安全 │ 情感告警 │ 坐席状态 │ LLM 控制
"""

import redis.asyncio as aioredis
from redis.asyncio import ConnectionPool
from app.config import get_settings

settings = get_settings()

# 异步连接池
_redis_pool: ConnectionPool | None = None


async def get_redis_pool() -> ConnectionPool:
    """获取或创建 Redis 连接池"""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = ConnectionPool.from_url(
            settings.REDIS_URL,
            max_connections=settings.REDIS_POOL_SIZE,
            decode_responses=True,
        )
    return _redis_pool


async def get_redis() -> aioredis.Redis:
    """FastAPI 依赖 / 内部调用 — 获取 Redis 客户端"""
    pool = await get_redis_pool()
    return aioredis.Redis(connection_pool=pool)


async def close_redis():
    """关闭 Redis 连接池"""
    global _redis_pool
    if _redis_pool:
        await _redis_pool.aclose()
        _redis_pool = None


# ============================================================
# Redis Key 命名规范 — 集中管理所有 Key 前缀
# ============================================================

class RedisKeys:
    """Redis Key 前缀常量 — 统一管理，避免硬编码"""

    # ---- 会话状态 (Session State) ----
    DIALOGUE = "dialogue"                # dialogue:{conv_id} 上下文 JSON
    SESSION_ACTIVE = "session:active"    # session:active:{user_id} → conv_id
    SESSION_LOCK = "session:lock"        # session:lock:{conv_id} 并发锁

    # ---- 热点知识 (Hot Knowledge) ----
    RAG_CACHE = "rag_cache"              # rag_cache:{md5} 检索结果
    KNOWLEDGE_HOT = "knowledge:hot"      # knowledge:hot:{tenant_id} ZSET 热榜
    KNOWLEDGE_DOC_VIEW = "knowledge:doc" # knowledge:doc:{doc_id}:view 计数
    FAQ_HOT = "faq:hot"                  # faq:hot:{tenant_id} ZSET 热榜

    # ---- 意图分类 (Intent) ----
    INTENT_CACHE = "intent:cache"        # intent:cache:{md5} 结果缓存
    INTENT_STATS = "intent:stats"        # intent:stats:{tenant_id}:{date} HASH
    INTENT_RECENT = "intent:recent"      # intent:recent:{tenant_id} LIST

    # ---- 限流与安全 (Rate Limiting) ----
    RATE_LIMIT = "rate_limit"            # rate_limit:{tenant_id} ZSET
    RATE_LIMIT_API = "rate_limit:api"    # rate_limit:api:{api_key} ZSET
    RATE_LIMIT_IP = "rate_limit:ip"      # rate_limit:ip:{ip} ZSET
    BLACKLIST_IP = "blacklist:ip"        # SET
    BLACKLIST_USER = "blacklist:user"    # SET

    # ---- 情感与告警 (Sentiment & Alert) ----
    SENTIMENT_WINDOW = "sentiment:window"   # sentiment:window:{tenant_id} LIST
    SENTIMENT_ALERT = "sentiment:alert"     # sentiment:alert:{tenant_id} 冷却

    # ---- 坐席状态 (Agent Status) ----
    AGENT_STATUS = "agent:status"        # agent:status:{agent_id} HASH
    AGENT_QUEUE = "agent:queue"          # agent:queue:{tenant_id} LIST
    AGENT_HEARTBEAT = "agent:heartbeat"  # agent:heartbeat:{agent_id} STRING

    # ---- LLM 调用控制 ----
    LLM_QUOTA = "llm:quota"              # llm:quota:{tenant_id}:{date} STRING
    LLM_SEMAPHORE = "llm:semaphore"      # llm:semaphore:{model} STRING

    # ================================================================
    # 构建方法
    # ================================================================

    @staticmethod
    def dialogue(conv_id: str) -> str:
        return f"{RedisKeys.DIALOGUE}:{conv_id}"

    @staticmethod
    def session_active(user_id: int | str) -> str:
        return f"{RedisKeys.SESSION_ACTIVE}:{user_id}"

    @staticmethod
    def session_lock(conv_id: str) -> str:
        return f"{RedisKeys.SESSION_LOCK}:{conv_id}"

    @staticmethod
    def rag_cache(hash_str: str) -> str:
        return f"{RedisKeys.RAG_CACHE}:{hash_str}"

    @staticmethod
    def knowledge_hot(tenant_id: str) -> str:
        return f"{RedisKeys.KNOWLEDGE_HOT}:{tenant_id}"

    @staticmethod
    def knowledge_doc_view(doc_id: int) -> str:
        return f"{RedisKeys.KNOWLEDGE_DOC_VIEW}:{doc_id}:view"

    @staticmethod
    def faq_hot(tenant_id: str) -> str:
        return f"{RedisKeys.FAQ_HOT}:{tenant_id}"

    @staticmethod
    def intent_cache(hash_str: str) -> str:
        return f"{RedisKeys.INTENT_CACHE}:{hash_str}"

    @staticmethod
    def intent_stats(tenant_id: str, date_str: str) -> str:
        return f"{RedisKeys.INTENT_STATS}:{tenant_id}:{date_str}"

    @staticmethod
    def intent_recent(tenant_id: str) -> str:
        return f"{RedisKeys.INTENT_RECENT}:{tenant_id}"

    @staticmethod
    def rate_limit(tenant_id: str) -> str:
        return f"{RedisKeys.RATE_LIMIT}:{tenant_id}"

    @staticmethod
    def rate_limit_api(api_key: str) -> str:
        return f"{RedisKeys.RATE_LIMIT_API}:{api_key}"

    @staticmethod
    def rate_limit_ip(ip: str) -> str:
        return f"{RedisKeys.RATE_LIMIT_IP}:{ip}"

    @staticmethod
    def sentiment_window(tenant_id: str) -> str:
        return f"{RedisKeys.SENTIMENT_WINDOW}:{tenant_id}"

    @staticmethod
    def sentiment_alert(tenant_id: str) -> str:
        return f"{RedisKeys.SENTIMENT_ALERT}:{tenant_id}"

    @staticmethod
    def agent_status(agent_id: int | str) -> str:
        return f"{RedisKeys.AGENT_STATUS}:{agent_id}"

    @staticmethod
    def agent_queue(tenant_id: str) -> str:
        return f"{RedisKeys.AGENT_QUEUE}:{tenant_id}"

    @staticmethod
    def agent_heartbeat(agent_id: int | str) -> str:
        return f"{RedisKeys.AGENT_HEARTBEAT}:{agent_id}"

    @staticmethod
    def llm_quota(tenant_id: str, date_str: str) -> str:
        return f"{RedisKeys.LLM_QUOTA}:{tenant_id}:{date_str}"

    @staticmethod
    def llm_semaphore(model: str) -> str:
        return f"{RedisKeys.LLM_SEMAPHORE}:{model}"
