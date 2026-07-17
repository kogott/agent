"""
多租户上下文隔离
- 租户上下文管理
- 数据隔离中间件
"""

from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

# 上下文变量（协程安全）
_tenant_ctx: ContextVar["TenantContext | None"] = ContextVar("tenant_ctx", default=None)


@dataclass
class TenantContext:
    """租户上下文"""
    tenant_id: str
    tenant_name: str = ""
    tenant_type: str = "enterprise"  # enterprise / business_line
    parent_tenant_id: str | None = None
    config: dict = field(default_factory=dict)


def set_tenant_ctx(ctx: TenantContext) -> None:
    """设置当前协程的租户上下文"""
    _tenant_ctx.set(ctx)


def get_tenant_ctx() -> TenantContext | None:
    """获取当前协程的租户上下文"""
    return _tenant_ctx.get(None)


def get_tenant_id() -> str:
    """快捷获取当前租户ID"""
    ctx = _tenant_ctx.get(None)
    return ctx.tenant_id if ctx else "default"


class TenantIsolation:
    """
    租户数据隔离工具
    为数据库查询自动添加租户过滤条件
    """

    @staticmethod
    def filter_by_tenant(query, model, tenant_id: str | None = None):
        """为 SQLAlchemy 查询添加租户过滤"""
        tid = tenant_id or get_tenant_id()
        if hasattr(model, "tenant_id"):
            return query.filter(model.tenant_id == tid)
        return query  # 无租户字段的模型不隔离

    @staticmethod
    def milvus_expr(tenant_id: str | None = None) -> str:
        """生成 Milvus 查询的租户过滤表达式"""
        tid = tenant_id or get_tenant_id()
        return f'tenant_id == "{tid}"'
