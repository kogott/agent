"""
工具注册中心
- 统一管理所有可用工具
- 生成 OpenAI/DeepSeek Function Calling Schema
- 工具执行与结果序列化
"""

import json
import logging
from typing import Any, Callable, Awaitable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ToolDefinition:
    """工具定义"""
    name: str                          # 工具唯一名称
    description: str                   # 自然语言描述
    parameters: dict                   # JSON Schema 参数定义
    handler: Callable[..., Awaitable[dict]]  # 执行函数
    require_human_approval: bool = False  # 是否需要人工审核
    category: str = "general"          # 分类: crm / order / logistics / payment


class ToolRegistry:
    """
    工具注册中心 — 管理所有 Function Calling 工具
    """

    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """注册工具"""
        self._tools[tool.name] = tool
        logger.info(f"[TOOL] registered: {tool.name} ({tool.category})")

    def get(self, name: str) -> ToolDefinition | None:
        """获取工具定义"""
        return self._tools.get(name)

    def list_all(self) -> list[ToolDefinition]:
        """获取所有工具"""
        return list(self._tools.values())

    def list_by_category(self, category: str) -> list[ToolDefinition]:
        """按分类获取工具"""
        return [t for t in self._tools.values() if t.category == category]

    def get_functions_schema(self) -> list[dict]:
        """
        生成 OpenAI/DeepSeek Function Calling 格式的 Schema 列表
        """
        schemas = []
        for tool in self._tools.values():
            schemas.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            })
        return schemas

    async def execute(self, name: str, arguments: dict, tenant_id: str = "default") -> dict:
        """
        执行工具调用

        Args:
            name: 工具名称
            arguments: 参数
            tenant_id: 租户ID

        Returns:
            {"success": True/False, "data": ..., "error": "..."}
        """
        tool = self._tools.get(name)
        if not tool:
            return {"success": False, "error": f"工具 '{name}' 不存在"}

        try:
            result = await tool.handler(**arguments, tenant_id=tenant_id)
            logger.info(f"[TOOL] execute: {name}({json.dumps(arguments, ensure_ascii=False)[:100]}) -> success")
            return {"success": True, "data": result, "tool_name": name}
        except Exception as e:
            logger.error(f"[TOOL] failed: {name}: {e}")
            return {"success": False, "error": str(e), "tool_name": name}


# 全局单例
tool_registry = ToolRegistry()
