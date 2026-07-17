"""
知识图谱模块
- 电商领域知识图谱（商品-政策-售后流程关联）
- 基于 NetworkX 轻量级内存图
- 辅助 FAQ 路由和关联推荐
"""

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class KnowledgeGraph:
    """
    电商知识图谱 — 轻量级 NetworkX 实现

    节点类型:
    - product: 商品分类
    - policy: 政策条款
    - process: 售后流程步骤
    - condition: 前置条件

    边关系:
    - applies_to: 政策 → 商品分类
    - requires: 流程步骤 → 前置条件
    - leads_to: 流程步骤 → 下一个步骤
    - related: 通用关联
    """

    def __init__(self):
        self.graph = None  # 懒加载
        self.node_index: dict[str, dict] = {}  # 文本索引

    def _ensure_graph(self):
        """懒加载 NetworkX"""
        if self.graph is None:
            try:
                import networkx as nx
                self.graph = nx.Graph()
                logger.info("[OK] Knowledge graph initialized (NetworkX)")
            except ImportError:
                self.graph = False  # 标记不可用
                logger.warning("[SKIP] NetworkX not installed, knowledge graph disabled")

    # ---- 构建图谱 ----
    def build_from_config(self, config: dict) -> None:
        """
        从配置字典构建图谱
        config = {
            "products": [{"id": "p1", "name": "电子产品", "keywords": ["手机","电脑"]}],
            "policies": [{"id": "pol1", "name": "7天无理由退货", "applies_to": ["p1"]}],
            "processes": [{"id": "proc1", "steps": [{"name":"申请退换货","requires":["within_7days"]}]}],
        }
        """
        self._ensure_graph()
        if self.graph is False:
            return

        import networkx as nx

        # 添加产品节点
        for prod in config.get("products", []):
            self.graph.add_node(prod["id"], type="product", name=prod["name"], keywords=prod.get("keywords", []))
            self._index_node(prod["id"], prod)

        # 添加政策节点和边
        for policy in config.get("policies", []):
            self.graph.add_node(policy["id"], type="policy", name=policy["name"])
            self._index_node(policy["id"], policy)
            for target in policy.get("applies_to", []):
                self.graph.add_edge(policy["id"], target, relation="applies_to")

        # 添加流程节点和边
        for proc in config.get("processes", []):
            steps = proc.get("steps", [])
            for i, step in enumerate(steps):
                node_id = f"{proc['id']}_s{i}"
                self.graph.add_node(
                    node_id, type="process",
                    name=step.get("name", f"步骤{i+1}"),
                    description=step.get("description", ""),
                    stage=i+1,
                )
                self._index_node(node_id, step)
                # 步骤间关系
                if i > 0:
                    prev_id = f"{proc['id']}_s{i-1}"
                    self.graph.add_edge(prev_id, node_id, relation="leads_to")
                # 前置条件
                for req in step.get("requires", []):
                    req_id = f"condition:{req}"
                    if req_id not in self.graph:
                        self.graph.add_node(req_id, type="condition", name=req)
                    self.graph.add_edge(node_id, req_id, relation="requires")

        logger.info(f"知识图谱已构建: {self.graph.number_of_nodes()} 节点, {self.graph.number_of_edges()} 边")

    # ---- 查询 ----
    def search_related(self, query: str, top_k: int = 3) -> list[dict]:
        """
        搜索与查询相关的知识图谱节点
        """
        if self.graph is None or self.graph is False:
            return []

        results = []
        query_lower = query.lower()

        for node_id in self.graph.nodes():
            node_data = dict(self.graph.nodes[node_id])
            name = node_data.get("name", "")
            keywords = node_data.get("keywords", [])

            # 匹配名称或关键词
            score = 0
            if any(kw.lower() in query_lower for kw in keywords):
                score = 0.8
            elif name.lower() in query_lower or query_lower in name.lower():
                score = 0.6

            if score > 0:
                # 获取关联节点
                neighbors = []
                for neighbor in self.graph.neighbors(node_id):
                    edge = self.graph.get_edge_data(node_id, neighbor)
                    neighbor_data = dict(self.graph.nodes[neighbor])
                    neighbors.append({
                        "id": neighbor,
                        "name": neighbor_data.get("name", neighbor),
                        "type": neighbor_data.get("type", ""),
                        "relation": edge.get("relation", "related"),
                    })

                results.append({
                    "id": node_id,
                    "name": name,
                    "type": node_data.get("type", ""),
                    "score": score,
                    "neighbors": neighbors,
                })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    def get_process_steps(self, process_name: str) -> list[dict]:
        """获取售后流程步骤"""
        if self.graph is None or self.graph is False:
            return []

        steps = []
        for node_id in self.graph.nodes():
            node_data = dict(self.graph.nodes[node_id])
            if node_data.get("type") == "process" and node_data.get("name"):
                steps.append({
                    "node_id": node_id,
                    "name": node_data["name"],
                    "description": node_data.get("description", ""),
                    "stage": node_data.get("stage", 0),
                })

        steps.sort(key=lambda x: x["stage"])
        return steps

    # ---- 辅助 ----
    def _index_node(self, node_id: str, data: dict) -> None:
        """索引节点文本供搜索"""
        self.node_index[node_id] = data

    def to_dict(self) -> dict:
        """导出为字典"""
        if self.graph is None or self.graph is False:
            return {}
        import networkx as nx
        return nx.node_link_data(self.graph)


# 全局单例
knowledge_graph = KnowledgeGraph()
