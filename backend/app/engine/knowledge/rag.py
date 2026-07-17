"""
RAG 检索增强生成引擎
- 编排检索 → 重排序 → 结果注入 Prompt
- 缓存热点查询到 Redis
"""

import time
import logging
import hashlib
import json
from app.engine.knowledge.retriever import retriever, SearchResult
from app.engine.knowledge.re_ranker import re_ranker
from app.infrastructure.redis import get_redis
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class RAGEngine:
    """
    RAG 引擎 — 检索 + 重排序 + 缓存
    """

    CACHE_PREFIX = "rag_cache:"
    CACHE_TTL = 1800  # 30分钟缓存

    async def retrieve(
        self,
        query: str,
        tenant_id: str = "default",
        top_k: int | None = None,
        use_cache: bool = True,
    ) -> tuple[str, list[SearchResult]]:
        """
        检索知识库，返回格式化的上下文文本和检索结果列表

        Args:
            query: 用户查询
            tenant_id: 租户ID
            top_k: 返回数量
            use_cache: 是否使用缓存

        Returns:
            (知识上下文字符串, 检索结果列表)
        """
        start = time.time()

        # 1. 检查缓存
        if use_cache:
            cached = await self._get_cache(query, tenant_id)
            if cached:
                elapsed = (time.time() - start) * 1000
                logger.info(f"[RAG-CACHE] query='{query[:30]}...', elapsed={elapsed:.1f}ms")
                return cached, []

        # 2. 混合检索
        results = await retriever.search(query, tenant_id, top_k)

        # 3. 重排序
        if len(results) > 1:
            results = re_ranker.rerank(query, results)

        # 4. 构建上下文
        context = self._build_context(results)

        # 5. 写入缓存
        if use_cache and results:
            await self._set_cache(query, tenant_id, context)

        elapsed = (time.time() - start) * 1000
        logger.info(f"[RAG] results={len(results)}, top_score={results[0].score:.3f} (if results), elapsed={elapsed:.1f}ms")
        return context, results

    def _build_context(self, results: list[SearchResult]) -> str:
        """将检索结果构建为知识上下文字符串"""
        if not results:
            return "暂无相关知识库内容"

        chunks = []
        for i, result in enumerate(results[:settings.RAG_TOP_K]):
            title = f"[{result.title}]" if result.title else ""
            chunks.append(f"【相关知识 {i+1}】{title}\n{result.content}")

        return "\n\n---\n\n".join(chunks)

    async def _get_cache(self, query: str, tenant_id: str) -> str | None:
        """从 Redis 获取缓存"""
        try:
            r = await get_redis()
            key = self._cache_key(query, tenant_id)
            data = await r.get(key)
            return data
        except Exception as e:
            logger.debug(f"RAG 缓存读取失败: {e}")
            return None

    async def _set_cache(self, query: str, tenant_id: str, context: str) -> None:
        """写入 Redis 缓存"""
        try:
            r = await get_redis()
            key = self._cache_key(query, tenant_id)
            await r.setex(key, self.CACHE_TTL, context)
        except Exception as e:
            logger.debug(f"RAG 缓存写入失败: {e}")

    def _cache_key(self, query: str, tenant_id: str) -> str:
        """生成缓存 key"""
        h = hashlib.md5(f"{tenant_id}:{query}".encode()).hexdigest()[:16]
        return f"{self.CACHE_PREFIX}{h}"


# 全局单例
rag_engine = RAGEngine()
