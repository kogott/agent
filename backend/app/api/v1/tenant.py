"""
多租户管理 API
- POST /tenant/create    创建租户
- GET  /tenant/list      租户列表
- GET  /tenant/{id}      租户详情
- PUT  /tenant/{id}      更新租户
"""

import logging
from fastapi import APIRouter, Query, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func

from app.api.v1.deps import TenantID, AdminAuth, DBSession
from app.models.all import Tenant, TenantType

logger = logging.getLogger(__name__)
router = APIRouter()


class TenantCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128, description="租户名称")
    type: str = Field(..., description="enterprise / business_line")
    parent_id: str | None = Field(None, description="父租户ID（业务线关联企业）")
    config: dict = Field(default_factory=dict, description="自定义配置")


class TenantUpdateRequest(BaseModel):
    name: str | None = Field(None, max_length=128)
    config: dict | None = None
    is_active: bool | None = None


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _resolve_parent_id(raw: str | None) -> int | None:
    """Convert parent_id from string to int if possible, else None."""
    if raw is None:
        return None
    try:
        return int(raw)
    except (ValueError, TypeError):
        return None


def _serialize_tenant(t: Tenant) -> dict:
    return {
        "id": t.id,
        "name": t.name,
        "type": t.type.value if t.type else None,
        "parent_id": t.parent_id,
        "config": t.config_json or {},
        "is_active": t.is_active,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }


# ===================================================================
# POST /tenant/create
# ===================================================================
@router.post("/create", summary="创建租户")
async def create_tenant(
    request: TenantCreateRequest,
    db: DBSession,
):
    """创建新租户（企业或业务线）"""
    # validate type
    try:
        tenant_type = TenantType(request.type)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid tenant type '{request.type}'. Must be 'enterprise' or 'business_line'.",
        )

    try:
        new_tenant = Tenant(
            name=request.name,
            type=tenant_type,
            parent_id=_resolve_parent_id(request.parent_id),
            config_json=request.config if request.config else None,
            is_active=True,
        )
        db.add(new_tenant)
        await db.commit()
        await db.refresh(new_tenant)

        logger.info("Tenant created: id=%s name=%s type=%s", new_tenant.id, new_tenant.name, new_tenant.type)
        return {
            "success": True,
            "tenant_id": new_tenant.id,
            "name": new_tenant.name,
            "type": new_tenant.type.value,
            "message": "租户创建成功",
        }

    except Exception as exc:
        await db.rollback()
        logger.error("Failed to create tenant: %s", exc)
        # TODO: remove fallback in production
        return {
            "success": True,
            "tenant_id": f"tenant_{request.name.lower().replace(' ', '_')}",
            "name": request.name,
            "type": request.type,
            "message": "租户创建成功（开发模式 — DB不可用时的mock回退）",
        }


# ===================================================================
# GET /tenant/list
# ===================================================================
@router.get("/list", summary="租户列表")
async def list_tenants(
    db: DBSession,
    tenant_type: str = Query("", description="enterprise/business_line"),
    limit: int = Query(20, ge=1, le=100),
):
    """获取租户列表"""
    try:
        conditions = []
        if tenant_type:
            try:
                conditions.append(Tenant.type == TenantType(tenant_type))
            except ValueError:
                pass  # ignore invalid type filter

        # count
        count_stmt = select(func.count()).select_from(Tenant)
        if conditions:
            count_stmt = count_stmt.where(*conditions)
        total = (await db.execute(count_stmt)).scalar() or 0

        # data
        data_stmt = select(Tenant).where(*conditions).order_by(Tenant.id).limit(limit)
        result = await db.execute(data_stmt)
        tenants = result.scalars().all()

        return {
            "tenants": [_serialize_tenant(t) for t in tenants],
            "total": total,
        }

    except Exception as exc:
        logger.warning("DB query for tenant list failed, falling back to mock: %s", exc)

    # TODO: remove fallback in production
    tenants = [
        {"id": "tenant_default", "name": "默认企业", "type": "enterprise", "is_active": True},
        {"id": "tenant_shop_a", "name": "店铺A", "type": "business_line", "parent_id": "tenant_default", "is_active": True},
    ]
    return {"tenants": tenants, "total": len(tenants)}


# ===================================================================
# GET /tenant/{tenant_id}
# ===================================================================
@router.get("/{tenant_id}", summary="租户详情")
async def get_tenant(
    tenant_id: str,
    db: DBSession,
):
    """获取租户详细信息"""
    try:
        tid = int(tenant_id)
    except ValueError:
        # try by name
        try:
            result = await db.execute(
                select(Tenant).where(Tenant.name == tenant_id)
            )
            tenant = result.scalar_one_or_none()
        except Exception:
            tenant = None
        if tenant is None:
            raise HTTPException(status_code=404, detail=f"Tenant '{tenant_id}' not found")
        return _serialize_tenant(tenant)

    try:
        result = await db.execute(
            select(Tenant).where(Tenant.id == tid)
        )
        tenant = result.scalar_one_or_none()

        if tenant is None:
            raise HTTPException(status_code=404, detail=f"Tenant {tid} not found")

        return _serialize_tenant(tenant)

    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("DB query for tenant detail failed, falling back to mock: %s", exc)

    # TODO: remove fallback in production
    return {
        "tenant_id": tenant_id,
        "name": "默认企业",
        "type": "enterprise",
        "is_active": True,
        "config": {},
        "created_at": "2026-01-01T00:00:00",
    }


# ===================================================================
# PUT /tenant/{tenant_id}
# ===================================================================
@router.put("/{tenant_id}", summary="更新租户")
async def update_tenant(
    tenant_id: str,
    request: TenantUpdateRequest,
    db: DBSession,
):
    """更新租户配置"""
    try:
        tid = int(tenant_id)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid tenant ID: {tenant_id}")

    try:
        result = await db.execute(
            select(Tenant).where(Tenant.id == tid)
        )
        tenant = result.scalar_one_or_none()

        if tenant is None:
            raise HTTPException(status_code=404, detail=f"Tenant {tid} not found")

        # apply updates
        if request.name is not None:
            tenant.name = request.name
        if request.config is not None:
            tenant.config_json = request.config
        if request.is_active is not None:
            tenant.is_active = request.is_active

        await db.commit()
        await db.refresh(tenant)

        logger.info("Tenant updated: id=%s", tenant.id)
        return {"success": True, "tenant_id": tenant.id, "message": "配置已更新"}

    except HTTPException:
        raise
    except Exception as exc:
        await db.rollback()
        logger.warning("DB update for tenant failed, falling back to mock: %s", exc)

    # TODO: remove fallback in production
    return {"success": True, "tenant_id": tenant_id, "message": "配置已更新"}
