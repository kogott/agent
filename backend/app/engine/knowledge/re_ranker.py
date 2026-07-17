"""
重排序模块
- 基于 bge-reranker-v2-m3 对检索结果精排
- 支持 fallback（模型不可用时降级为规则排序）
"""

import logging
from app.engine.knowledge.retriever import SearchResult

logger = logging.getLogger(__name__)

# 延迟加载，避免环境无 FlagEmbedding 时导入失败
_reranker_model = None


def _get_reranker():
    """懒加载 reranker 模型"""
    global _reranker_model
    if _reranker_model is None:
        try:
            from FlagEmbedding import FlagReranker
            _reranker_model = FlagReranker(
                "BAAI/bge-reranker-v2-m3",
                use_fp16=True,
            )
            logger.info("[OK] bge-reranker-v2-m3 model loaded")
        except Exception as e:
            logger.warning(f"[SKIP] reranker model load failed, using rule-based fallback: {e}")
            _reranker_model = False  # 标记为不可用
    return _reranker_model if _reranker_model is not False else None


class ReRanker:
    """
    重排序器
    - 主策略: bge-reranker-v2-m3 cross-encoder
    - 备用策略: 规则排序（评分 + 长度惩罚）
    """

    def rerank(self, query: str, results: list[SearchResult]) -> list[SearchResult]:
        """
        对检索结果重排序
        """
        if not results:
            return results

        model = _get_reranker()
        if model is not None:
            return self._model_rerank(model, query, results)
        else:
            return self._rule_rerank(query, results)

    def _model_rerank(self, model, query: str, results: list[SearchResult]) -> list[SearchResult]:
        """基于 cross-encoder 模型的重排序"""
        try:
            pairs = [[query, r.content] for r in results]
            scores = model.compute_score(pairs, normalize=True)

            # 处理单个结果的情况
            if not isinstance(scores, list):
                scores = [scores]

            for i, score in enumerate(scores):
                results[i].score = float(score)

            results.sort(key=lambda x: x.score, reverse=True)
            logger.debug(f"Reranker 完成: {len(results)} 条结果已重排")
        except Exception as e:
            logger.error(f"Reranker 模型排序失败: {e}，降级为规则排序")
            return self._rule_rerank(query, results)

        return results

    def _rule_rerank(self, query: str, results: list[SearchResult]) -> list[SearchResult]:
        """
        规则重排序（后备策略）
        - 评分加权: 原始评分 60% + 查询关键词命中率 30% + 长度奖励 10%
        """
        query_chars = set(query)

        for r in results:
            content_chars = set(r.content)
            # 字符级命中率
            char_overlap = len(query_chars & content_chars) / max(len(query_chars), 1)
            # 长度惩罚：过短和过长都不好，500-1000字最佳
            length = len(r.content)
            length_score = 1.0 if 500 <= length <= 1000 else max(0, 1 - abs(length - 750) / 2000)

            r.score = r.score * 0.6 + char_overlap * 0.3 + length_score * 0.1

        results.sort(key=lambda x: x.score, reverse=True)
        logger.debug(f"规则重排完成: {len(results)} 条结果")
        return results


# 全局单例
re_ranker = ReRanker()
