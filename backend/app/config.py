"""
全局配置管理 — 基于 pydantic-settings，支持 .env 文件和环境变量
"""

from pydantic_settings import BaseSettings
from typing import Literal
from functools import lru_cache


class Settings(BaseSettings):
    """应用配置"""

    # ---- 应用 ----
    APP_NAME: str = "ecommerce-cs-bot"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENV: Literal["dev", "staging", "prod"] = "dev"

    # ---- 安全 ----
    SECRET_KEY: str = ""  # 必须从环境变量设置，默认空强制启动校验
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    # ---- 服务器 ----
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4

    # CORS — 支持逗号分隔的环境变量: "http://a.com,http://b.com"
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173,http://localhost:8000,http://127.0.0.1:8000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    # ---- PostgreSQL ----
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_USER: str = "csbot"
    DB_PASSWORD: str = ""  # 生产环境必须设置，空密码启动时警告
    DB_NAME: str = "csbot"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10

    @property
    def DATABASE_URL(self) -> str:
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    @property
    def DATABASE_URL_SYNC(self) -> str:
        return f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    # ---- Redis ----
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0
    REDIS_POOL_SIZE: int = 50
    SESSION_TTL: int = 3600  # 会话过期时间（秒）

    @property
    def REDIS_URL(self) -> str:
        pw = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{pw}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # ---- Milvus ----
    MILVUS_HOST: str = "localhost"
    MILVUS_PORT: int = 19530
    MILVUS_DIM: int = 4096  # DeepSeek Embedding 维度
    # 4 个 Collection
    MILVUS_COLLECTION_KNOWLEDGE_CHUNKS: str = "knowledge_chunks"
    MILVUS_COLLECTION_FAQ: str = "faq_vectors"
    MILVUS_COLLECTION_CONVERSATION: str = "conversation_vectors"
    MILVUS_COLLECTION_USER_PROFILE: str = "user_profile_vectors"
    # 向后兼容
    @property
    def MILVUS_COLLECTION(self) -> str:
        return self.MILVUS_COLLECTION_KNOWLEDGE_CHUNKS

    # ---- DeepSeek API (Chat) ----
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL_CHAT: str = "deepseek-chat"
    DEEPSEEK_MAX_TOKENS: int = 2048
    DEEPSEEK_TEMPERATURE: float = 0.7
    DEEPSEEK_TIMEOUT: float = 15.0  # 秒

    # ---- Embedding API (独立配置，DeepSeek 无 Embedding 服务) ----
    EMBEDDING_API_KEY: str = ""  # 默认使用 DEEPSEEK_API_KEY
    EMBEDDING_BASE_URL: str = ""  # 默认使用 DEEPSEEK_BASE_URL
    EMBEDDING_MODEL: str = "bge-m3"  # silionflow / aliyun 等提供的 embedding 模型
    EMBEDDING_DIM: int = 1024  # bge-m3 默认维度

    @property
    def embedding_api_key(self) -> str:
        return self.EMBEDDING_API_KEY or self.DEEPSEEK_API_KEY

    @property
    def embedding_base_url(self) -> str:
        return self.EMBEDDING_BASE_URL or self.DEEPSEEK_BASE_URL

    # ---- RAG 参数 ----
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 128
    RAG_TOP_K: int = 5
    RAG_SCORE_THRESHOLD: float = 0.6

    # ---- 对话参数 ----
    MAX_CONTEXT_TURNS: int = 20
    SUMMARY_TRIGGER_TURNS: int = 15  # 超过此轮数触发摘要压缩

    # ---- 限流 ----
    RATE_LIMIT_PER_SECOND: int = 100  # 单租户每秒请求上限
    RATE_LIMIT_WINDOW: int = 1  # 滑动窗口（秒）

    # ---- Redis TTL 各场景配置 ----
    REDIS_SESSION_TTL: int = 3600         # 会话上下文过期 (秒)
    REDIS_RAG_CACHE_TTL: int = 1800       # RAG 检索缓存 (秒)
    REDIS_INTENT_CACHE_TTL: int = 600     # 意图识别缓存 (秒)
    REDIS_SENTIMENT_ALERT_TTL: int = 300  # 情感告警冷却 (秒)
    REDIS_AGENT_HEARTBEAT_TTL: int = 30   # 坐席心跳超时 (秒)
    REDIS_HOT_KNOWLEDGE_TTL: int = 86400  # 热点知识排行榜 (秒=1天)
    REDIS_BLACKLIST_TTL: int = 86400      # 黑名单过期 (秒=1天)

    # ---- 情感分析阈值 ----
    SENTIMENT_MILD_THRESHOLD: int = 3  # >=3 轻度负面
    SENTIMENT_SEVERE_THRESHOLD: int = 4  # >=4 重度负面，转人工

    # ---- 转人工策略 ----
    HANDOFF_UNRESOLVED_TURNS: int = 2  # 连续未解决轮数触发转人工
    HANDOFF_INTENT_CONFIDENCE_LOW: float = 0.5  # 意图置信度低于此值连续次数触发

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


@lru_cache()
def get_settings() -> Settings:
    return Settings()
