"""
DeepSeek LLM API 客户端封装
- 兼容 OpenAI SDK，直接使用 openai 包
- 支持 Chat Completion 和 Function Calling
- 支持 Embedding（如需备用模型也在此切换）
"""

from openai import AsyncOpenAI
from app.config import get_settings
from typing import Any
import logging

logger = logging.getLogger(__name__)
settings = get_settings()

# 全局异步客户端（单例，连接复用）
_async_client: AsyncOpenAI | None = None


def get_client() -> AsyncOpenAI:
    """获取 DeepSeek 异步客户端"""
    global _async_client
    if _async_client is None:
        _async_client = AsyncOpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
            timeout=settings.DEEPSEEK_TIMEOUT,
            max_retries=2,
        )
        logger.info(f"DeepSeek 客户端已初始化: {settings.DEEPSEEK_BASE_URL}")
    return _async_client


async def chat_completion(
    messages: list[dict[str, str]],
    tools: list[dict] | None = None,
    tool_choice: str = "auto",
    temperature: float | None = None,
    max_tokens: int | None = None,
    stream: bool = False,
) -> Any:
    """
    调用 DeepSeek Chat Completion

    Args:
        messages: 对话消息列表 [{"role":"user","content":"..."}]
        tools: Function Calling 工具定义列表
        tool_choice: 工具选择策略 auto/none/required
        temperature: 温度，默认使用配置值
        max_tokens: 最大输出 token
        stream: 是否流式返回

    Returns:
        ChatCompletion 对象 或 AsyncStream
    """
    client = get_client()
    kwargs: dict[str, Any] = {
        "model": settings.DEEPSEEK_MODEL_CHAT,
        "messages": messages,
        "temperature": temperature if temperature is not None else settings.DEEPSEEK_TEMPERATURE,
        "max_tokens": max_tokens or settings.DEEPSEEK_MAX_TOKENS,
        "stream": stream,
    }
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = tool_choice

    return await client.chat.completions.create(**kwargs)


async def get_embedding(texts: list[str]) -> list[list[float]]:
    """
    获取文本向量（Embedding）

    策略:
    1. 如果配置了独立的 EMBEDDING_BASE_URL，使用远程 Embedding API（批量调用）
    2. 否则使用本地 FlagEmbedding 模型 (BGE-M3)，避免 DeepSeek 无 Embedding 服务的问题

    Args:
        texts: 待向量化的文本列表

    Returns:
        向量列表，每个向量为 float 列表
    """
    if not texts:
        return []

    # 策略 1: 远程 Embedding API
    if settings.EMBEDDING_BASE_URL and settings.EMBEDDING_BASE_URL != settings.DEEPSEEK_BASE_URL:
        return await _remote_embedding(texts)

    # 策略 2: 本地模型
    return await _local_embedding(texts)


async def _remote_embedding(texts: list[str]) -> list[list[float]]:
    """使用远程 Embedding API (SiliconFlow / Aliyun 等) 批量向量化"""
    from openai import AsyncOpenAI

    client = AsyncOpenAI(
        api_key=settings.embedding_api_key,
        base_url=settings.embedding_base_url,
        timeout=30.0,
        max_retries=2,
    )

    resp = await client.embeddings.create(
        model=settings.EMBEDDING_MODEL,
        input=texts,  # 批量传入，一次 API 调用
    )
    # 按输入顺序返回
    embeddings = sorted(resp.data, key=lambda x: x.index)
    return [item.embedding for item in embeddings]


async def _local_embedding(texts: list[str]) -> list[list[float]]:
    """使用本地 BGE-M3 模型向量化（通过 FlagEmbedding）"""
    try:
        from FlagEmbedding import BGEM3FlagModel
    except ImportError:
        raise RuntimeError(
            "本地 Embedding 需要 FlagEmbedding 库，请安装: pip install FlagEmbedding\n"
            "或设置 EMBEDDING_BASE_URL 使用远程 API"
        )

    # 懒加载全局模型
    global _local_embedding_model
    if "_local_embedding_model" not in globals() or _local_embedding_model is None:
        logger.info("正在加载本地 Embedding 模型: BAAI/bge-m3 ...")
        _local_embedding_model = BGEM3FlagModel(
            "BAAI/bge-m3",
            use_fp16=True,
        )
        logger.info("本地 Embedding 模型加载完成")

    # BGE-M3 返回 dense + sparse 向量，这里取 dense
    outputs = _local_embedding_model.encode(
        texts,
        return_dense=True,
        return_sparse=False,
        return_colbert_vecs=False,
    )
    return outputs["dense_vecs"].tolist()


# 本地模型缓存
_local_embedding_model = None


async def health_check() -> bool:
    """检查 DeepSeek API 连通性"""
    try:
        client = get_client()
        await client.models.list()
        return True
    except Exception as e:
        logger.error(f"DeepSeek API 连通性检查失败: {e}")
        return False
