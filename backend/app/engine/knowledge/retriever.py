"""
Milvus 向量检索器
- Embedding 向量化
- Milvus 相似度搜索
- 混合检索（向量 + BM25 关键词）
"""

import time
import logging
from dataclasses import dataclass
from app.llm.client import get_embedding
from app.config import get_settings
import jieba
from collections import Counter
import re

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class SearchResult:
    """检索结果"""
    content: str
    score: float        # 综合评分 0-1
    vector_score: float  # 向量相似度
    keyword_score: float  # 关键词匹配度
    doc_id: str | None = None
    chunk_index: int = 0
    title: str = ""


class HybridRetriever:
    """
    混合检索器 — 向量相似度 + BM25 关键词
    """

    def __init__(self):
        self.top_k = settings.RAG_TOP_K
        self.score_threshold = settings.RAG_SCORE_THRESHOLD
        self.vector_weight = 0.7   # 向量相似度权重
        self.keyword_weight = 0.3  # 关键词权重

    async def search(
        self,
        query: str,
        tenant_id: str = "default",
        top_k: int | None = None,
    ) -> list[SearchResult]:
        """
        混合检索主入口

        Args:
            query: 用户查询
            tenant_id: 租户ID
            top_k: 返回结果数量
        """
        start = time.time()
        k = top_k or self.top_k

        # 1. 向量检索
        vector_results = await self._vector_search(query, tenant_id, k * 2)

        # 2. 关键词检索（对向量结果重排序 + 对全量做BM25补充）
        query_keywords = self._tokenize(query)
        hybrid_results = []

        for vr in vector_results:
            chunk_keywords = self._tokenize(vr.content)
            keyword_score = self._compute_keyword_score(query_keywords, chunk_keywords)
            combined = vr.vector_score * self.vector_weight + keyword_score * self.keyword_weight
            hybrid_results.append(SearchResult(
                content=vr.content,
                score=combined,
                vector_score=vr.vector_score,
                keyword_score=keyword_score,
                doc_id=vr.doc_id,
                chunk_index=vr.chunk_index,
                title=vr.title,
            ))

        # 按综合评分排序
        hybrid_results.sort(key=lambda x: x.score, reverse=True)

        # 过滤低分结果
        filtered = [r for r in hybrid_results if r.score >= self.score_threshold]

        result = filtered[:k]
        elapsed = (time.time() - start) * 1000
        logger.info(f"[SEARCH] query='{query[:30]}...', results={len(result)}, top_score={result[0].score if result else 0:.3f}, elapsed={elapsed:.1f}ms")
        return result

    async def _vector_search(self, query: str, tenant_id: str, limit: int) -> list[SearchResult]:
        """向量相似度检索"""
        try:
            from app.infrastructure.milvus import get_collection, VECTOR_FIELD, TEXT_FIELD, TENANT_FIELD

            # 获取查询向量
            embeddings = await get_embedding([query])
            query_vector = embeddings[0]

            # Milvus 搜索
            collection = get_collection()
            search_params = {"metric_type": "COSINE", "params": {"ef": 64}}
            results = collection.search(
                data=[query_vector],
                anns_field=VECTOR_FIELD,
                param=search_params,
                limit=limit,
                expr=f'{TENANT_FIELD} == "{tenant_id}"',
                output_fields=[TEXT_FIELD],
            )

            search_results = []
            for hits in results:
                for hit in hits:
                    search_results.append(SearchResult(
                        content=hit.entity.get(TEXT_FIELD, ""),
                        score=hit.score,
                        vector_score=hit.score,
                        keyword_score=0,
                    ))

            return search_results

        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            return []

    def _tokenize(self, text: str) -> list[str]:
        """中文分词"""
        # 过滤停用词
        stop_words = {"的", "了", "是", "我", "有", "和", "就", "不", "人", "都", "一", "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着", "没有", "看", "好", "自己", "这"}
        words = jieba.lcut(text)
        return [w for w in words if len(w) > 1 and w not in stop_words]

    def _compute_keyword_score(self, query_keywords: list[str], chunk_keywords: list[str]) -> float:
        """计算关键词匹配分数 (0-1)"""
        if not query_keywords:
            return 0.0

        chunk_counter = Counter(chunk_keywords)
        matches = sum(min(chunk_counter.get(kw, 0), 1) for kw in query_keywords)  # 二值化
        return matches / len(query_keywords)


# 全局单例
retriever = HybridRetriever()
