"""
管理后台 API
- GET /admin/dashboard    运营数据看板
- GET /admin/conversations  会话列表
- GET /admin/metrics       实时指标
"""

import logging
from datetime import datetime, date
from fastapi import APIRouter, Query
from sqlalchemy import select, func
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import TenantID, AdminAuth, DBSession
from app.models.all import (
    Tenant, Conversation, ConversationStatus,
    DailyMetric, AlertEvent, HumanAgent, AgentStatus,
    HandoffRecord, HandoffStatus, User,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# helper — resolve string tenant_id to integer pk
# ---------------------------------------------------------------------------
async def _resolve_tenant_id(db: AsyncSession, tenant_id: str) -> int | None:
    """Convert a string tenant_id (header) to the integer PK from the tenants table."""
    # try direct integer
    try:
        return int(tenant_id)
    except ValueError:
        pass
    # try matching by name
    result = await db.execute(
        select(Tenant.id).where(Tenant.name == tenant_id)
    )
    row = result.first()
    return row[0] if row else None


# ===================================================================
# GET /admin/dashboard
# ===================================================================
@router.get("/dashboard", summary="运营数据看板")
async def dashboard(
    auth: AdminAuth,
    db: DBSession,
    tenant_id: TenantID = "default",
):
    """
    获取核心运营指标：
    - 今日会话数
    - AI 首轮解决率
    - 转人工率
    - 平均响应时间
    - 情感评分分布
    """
    int_tid = await _resolve_tenant_id(db, tenant_id)

    if int_tid is not None:
        try:
            today_val = date.today()

            # ---- daily_metrics (today's row) ----
            metric_result = await db.execute(
                select(DailyMetric)
                .where(
                    DailyMetric.tenant_id == int_tid,
                    DailyMetric.stat_date == today_val,
                )
                .order_by(DailyMetric.created_at.desc())
                .limit(1)
            )
            today_metric = metric_result.scalar_one_or_none()

            # ---- conversation status counts ----
            status_counts: dict[str, int] = {}
            for s in ConversationStatus:
                cnt_result = await db.execute(
                    select(func.count())
                    .select_from(Conversation)
                    .where(
                        Conversation.tenant_id == int_tid,
                        Conversation.status == s,
                    )
                )
                status_counts[s.value] = cnt_result.scalar() or 0

            # ---- system health (unresolved alerts) ----
            alert_result = await db.execute(
                select(AlertEvent)
                .where(
                    AlertEvent.tenant_id == int_tid,
                    AlertEvent.is_resolved == False,
                )
                .limit(10)
            )
            alerts = alert_result.scalars().all()
            has_critical = any(a.severity.value == "critical" for a in alerts)
            has_warning = any(a.severity.value == "warning" for a in alerts)

            system_health = {
                "database": "degraded" if has_critical else ("warning" if has_warning else "healthy"),
                "llm_api": "healthy",
                "redis": "healthy",
                "milvus": "healthy",
                "unresolved_alerts": len(alerts),
            }

            # build real response from DB data
            if today_metric:
                return {
                    "period": today_val.isoformat(),
                    "source": "database",
                    "metrics": {
                        "total_conversations": today_metric.total_conversations,
                        "ai_resolved_rate": float(today_metric.first_resolution_rate or 0),
                        "handoff_rate": float(today_metric.handoff_rate or 0),
                        "avg_response_time_ms": today_metric.avg_response_time_ms or 0,
                        "avg_sentiment_score": 3.8,  # not directly in daily_metrics
                        "satisfaction_rate": float(today_metric.avg_satisfaction or 0),
                    },
                    "trends": {
                        "conversations_by_hour": [],
                        "handoff_by_hour": [],
                    },
                    "sentiment_distribution": today_metric.sentiment_distribution_json or {},
                    "intent_distribution": today_metric.intent_distribution_json or {},
                    "top_questions": today_metric.top_queries_json or [],
                    "system_health": system_health,
                }

            # daily_metrics row missing but tenant exists — return partial
            logger.info("No daily_metrics row for today, returning computed status counts")
            return {
                "period": today_val.isoformat(),
                "source": "database (partial)",
                "metrics": {
                    "total_conversations": sum(status_counts.values()),
                    "ai_resolved_rate": 0.0,
                    "handoff_rate": 0.0,
                    "avg_response_time_ms": 0,
                    "avg_sentiment_score": 0.0,
                    "satisfaction_rate": 0.0,
                },
                "trends": {"conversations_by_hour": [], "handoff_by_hour": []},
                "sentiment_distribution": {},
                "intent_distribution": {},
                "top_questions": [],
                "system_health": system_health,
            }

        except Exception as exc:
            logger.warning("DB query for dashboard failed, falling back to mock: %s", exc)

    # TODO: remove fallback in production
    return {
        "period": "today",
        "source": "mock",
        "metrics": {
            "total_conversations": 428,
            "ai_resolved_rate": 0.87,
            "handoff_rate": 0.13,
            "avg_response_time_ms": 1850,
            "avg_sentiment_score": 3.8,
            "satisfaction_rate": 0.92,
        },
        "trends": {
            "conversations_by_hour": [35, 42, 38, 55, 62, 58, 47, 52, 68, 72, 65, 59, 54, 48, 42, 38, 30, 25, 20, 15, 10, 8, 5, 3],
            "handoff_by_hour": [3, 4, 5, 6, 8, 7, 5, 6, 9, 11, 10, 8, 7, 6, 5, 4, 3, 3, 2, 2, 1, 1, 1, 0],
        },
        "sentiment_distribution": {
            "1_very_satisfied": 45,
            "2_normal": 180,
            "3_slightly_unsatisfied": 120,
            "4_unsatisfied": 62,
            "5_very_unsatisfied": 21,
        },
        "intent_distribution": {
            "consultation": 250,
            "transaction": 75,
            "complaint": 55,
            "after_sales": 30,
            "chitchat": 18,
        },
        "top_questions": [
            {"question": "如何申请退款", "count": 35},
            {"question": "物流怎么查", "count": 28},
            {"question": "订单什么时候发货", "count": 25},
            {"question": "退货流程是什么", "count": 22},
            {"question": "优惠券怎么用", "count": 18},
        ],
        "system_health": {
            "llm_api": "healthy",
            "redis": "healthy",
            "milvus": "healthy",
            "database": "healthy",
        },
    }


# ===================================================================
# GET /admin/conversations
# ===================================================================
@router.get("/conversations", summary="会话列表")
async def list_conversations(
    db: DBSession,
    status: str = Query("", description="active/human/closed"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    tenant_id: TenantID = "default",
):
    """
    获取会话列表，支持按状态筛选。返回会话基本信息含用户名。
    """
    int_tid = await _resolve_tenant_id(db, tenant_id)

    if int_tid is not None:
        try:
            # ---- build base where clause ----
            conditions = [Conversation.tenant_id == int_tid]
            if status:
                try:
                    status_enum = ConversationStatus(status)
                    conditions.append(Conversation.status == status_enum)
                except ValueError:
                    pass  # ignore invalid status string

            # ---- total count ----
            count_stmt = (
                select(func.count())
                .select_from(Conversation)
                .where(*conditions)
            )
            total = (await db.execute(count_stmt)).scalar() or 0

            # ---- data query with user join ----
            data_stmt = (
                select(Conversation)
                .options(joinedload(Conversation.user))
                .where(*conditions)
                .order_by(Conversation.updated_at.desc())
                .offset(offset)
                .limit(limit)
            )
            data_result = await db.execute(data_stmt)
            conversations = data_result.unique().scalars().all()

            items = []
            for conv in conversations:
                items.append({
                    "id": conv.id,
                    "user_id": conv.user_id,
                    "user_name": conv.user.name if conv.user else None,
                    "channel": conv.channel,
                    "status": conv.status.value if conv.status else None,
                    "turn_count": conv.turn_count,
                    "sentiment_score": conv.sentiment_score,
                    "satisfaction_score": conv.satisfaction_score,
                    "summary": conv.summary,
                    "created_at": conv.created_at.isoformat() if conv.created_at else None,
                    "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
                })

            return {
                "conversations": items,
                "total": total,
                "limit": limit,
                "offset": offset,
            }

        except Exception as exc:
            logger.warning("DB query for conversations failed, falling back to mock: %s", exc)

    # TODO: remove fallback in production
    return {
        "conversations": [],
        "total": 0,
        "limit": limit,
        "offset": offset,
        "message": "会话列表功能开发中，将在数据库集成后启用",
    }


# ===================================================================
# GET /admin/metrics
# ===================================================================
@router.get("/metrics", summary="实时指标")
async def realtime_metrics(
    db: DBSession,
    tenant_id: TenantID = "default",
):
    """获取实时运行指标 — 活跃会话、排队、坐席状态等"""
    int_tid = await _resolve_tenant_id(db, tenant_id)

    if int_tid is not None:
        try:
            # ---- active conversations ----
            active_result = await db.execute(
                select(func.count())
                .select_from(Conversation)
                .where(
                    Conversation.tenant_id == int_tid,
                    Conversation.status == ConversationStatus.ACTIVE,
                )
            )
            active_conversations = active_result.scalar() or 0

            # ---- pending handoff records ----
            pending_result = await db.execute(
                select(func.count())
                .select_from(HandoffRecord)
                .join(Conversation)
                .where(
                    Conversation.tenant_id == int_tid,
                    HandoffRecord.status == HandoffStatus.PENDING,
                )
            )
            waiting_in_queue = pending_result.scalar() or 0

            # ---- online agents ----
            online_result = await db.execute(
                select(func.count())
                .select_from(HumanAgent)
                .where(
                    HumanAgent.tenant_id == int_tid,
                    HumanAgent.status == AgentStatus.ONLINE,
                )
            )
            online_agents = online_result.scalar() or 0

            # ---- busy agents ----
            busy_result = await db.execute(
                select(func.count())
                .select_from(HumanAgent)
                .where(
                    HumanAgent.tenant_id == int_tid,
                    HumanAgent.status == AgentStatus.BUSY,
                )
            )
            busy_agents = busy_result.scalar() or 0

            # ---- avg queue wait (seconds) from handoff_records ----
            avg_wait_result = await db.execute(
                select(func.avg(
                    func.extract("epoch", func.now() - HandoffRecord.created_at)
                ))
                .select_from(HandoffRecord)
                .join(Conversation)
                .where(
                    Conversation.tenant_id == int_tid,
                    HandoffRecord.status == HandoffStatus.PENDING,
                )
            )
            avg_wait_row = avg_wait_result.scalar()
            avg_queue_wait_seconds = round(float(avg_wait_row), 1) if avg_wait_row is not None else 0.0

            return {
                "timestamp": datetime.now().isoformat(),
                "source": "database",
                "active_conversations": active_conversations,
                "waiting_in_queue": waiting_in_queue,
                "online_agents": online_agents,
                "busy_agents": busy_agents,
                "avg_queue_wait_seconds": avg_queue_wait_seconds,
                "llm_requests_per_minute": 0,  # requires separate metrics collector
                "avg_llm_latency_ms": 0,
            }

        except Exception as exc:
            logger.warning("DB query for realtime metrics failed, falling back to mock: %s", exc)

    # TODO: remove fallback in production
    return {
        "timestamp": datetime.now().isoformat(),
        "source": "mock",
        "active_conversations": 12,
        "waiting_in_queue": 3,
        "online_agents": 5,
        "busy_agents": 3,
        "avg_queue_wait_seconds": 45,
        "llm_requests_per_minute": 28,
        "avg_llm_latency_ms": 1200,
    }
