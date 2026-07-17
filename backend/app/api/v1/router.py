"""
API v1 路由汇总
"""

from fastapi import APIRouter
from app.api.v1.chat import router as chat_router
from app.api.v1.admin import router as admin_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.handoff import router as handoff_router
from app.api.v1.tenant import router as tenant_router

api_v1_router = APIRouter()

api_v1_router.include_router(chat_router, prefix="/chat", tags=["对话"])
api_v1_router.include_router(admin_router, prefix="/admin", tags=["管理"])
api_v1_router.include_router(knowledge_router, prefix="/knowledge", tags=["知识库"])
api_v1_router.include_router(handoff_router, prefix="/handoff", tags=["转人工"])
api_v1_router.include_router(tenant_router, prefix="/tenant", tags=["多租户"])
