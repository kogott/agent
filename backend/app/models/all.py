"""
SQLAlchemy 数据模型 — 6 域完整设计
  用户域 │ 会话域 │ 知识域 │ 工单域 │ 运营域 │ 系统域
"""

import uuid
from datetime import datetime
from sqlalchemy import (
    String, Integer, Float, Boolean, DateTime, Text,
    ForeignKey, Enum as SAEnum, JSON, Date, BigInteger, DECIMAL,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, backref
from app.infrastructure.db import Base
import enum


# ============================================================
# 枚举定义
# ============================================================

class TenantType(str, enum.Enum):
    ENTERPRISE = "enterprise"
    BUSINESS_LINE = "business_line"


class ConversationStatus(str, enum.Enum):
    ACTIVE = "active"
    PENDING_HANDOFF = "pending_handoff"
    HUMAN = "human"
    CLOSED = "closed"


class MessageRole(str, enum.Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"
    HUMAN_AGENT = "human_agent"


class TicketType(str, enum.Enum):
    COMPLAINT = "complaint"
    AFTER_SALES = "after_sales"
    CONSULTATION = "consultation"
    OTHER = "other"


class TicketStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING_USER = "waiting_user"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(str, enum.Enum):
    LOW = "low"
    NORMAL = "normal"
    URGENT = "urgent"
    CRITICAL = "critical"


class KnowledgeDocType(str, enum.Enum):
    DOC = "doc"
    FAQ = "faq"


class KnowledgeDocStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


# ============================================================
# 新增枚举 — 用户域
# ============================================================

class CustomerValueLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VIP = "vip"


class CustomerRiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TagSource(str, enum.Enum):
    AUTO = "auto"
    MANUAL = "manual"
    RULE = "rule"


class AgentStatus(str, enum.Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    BUSY = "busy"
    AWAY = "away"


# ============================================================
# 新增枚举 — 会话域
# ============================================================

class HandoffFromType(str, enum.Enum):
    AI = "ai"
    AGENT = "agent"


class HandoffStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    TIMEOUT = "timeout"


# ============================================================
# 新增枚举 — 知识域
# ============================================================

class KnowledgeGraphSource(str, enum.Enum):
    MANUAL = "manual"
    LLM_EXTRACT = "llm_extract"


class IntentSampleSource(str, enum.Enum):
    MANUAL = "manual"
    AUTO_COLLECT = "auto_collect"


# ============================================================
# 新增枚举 — 工单域
# ============================================================

class TicketOperationType(str, enum.Enum):
    CREATE = "create"
    ASSIGN = "assign"
    UPDATE = "update"
    RESOLVE = "resolve"
    CLOSE = "close"
    REOPEN = "reopen"


# ============================================================
# 新增枚举 — 运营域
# ============================================================

class AlertSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


# ============================================================
# 新增枚举 — 系统域
# ============================================================

class LLMPurpose(str, enum.Enum):
    INTENT = "intent"
    SENTIMENT = "sentiment"
    SUMMARY = "summary"
    CHAT = "chat"
    EMBEDDING = "embedding"


class ConfigValueType(str, enum.Enum):
    STRING = "string"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    JSON = "json"


# ============================================================
# 租户模型 (已有)
# ============================================================

class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="租户名称")
    type: Mapped[TenantType] = mapped_column(SAEnum(TenantType), nullable=False, comment="租户类型")
    parent_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=True, comment="父租户ID")
    config_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="租户自定义配置")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # 关系
    users: Mapped[list["User"]] = relationship(back_populates="tenant")
    conversations: Mapped[list["Conversation"]] = relationship(back_populates="tenant")
    knowledge_docs: Mapped[list["KnowledgeDoc"]] = relationship(back_populates="tenant")
    customer_tags: Mapped[list["CustomerTag"]] = relationship(back_populates="tenant")
    human_agents: Mapped[list["HumanAgent"]] = relationship(back_populates="tenant")
    knowledge_categories: Mapped[list["KnowledgeCategory"]] = relationship(back_populates="tenant")
    knowledge_graph_triples: Mapped[list["KnowledgeGraphTriple"]] = relationship(back_populates="tenant")
    intent_samples: Mapped[list["IntentSample"]] = relationship(back_populates="tenant")
    ticket_auto_rules: Mapped[list["TicketAutoRule"]] = relationship(back_populates="tenant")
    daily_metrics: Mapped[list["DailyMetric"]] = relationship(back_populates="tenant")
    alert_events: Mapped[list["AlertEvent"]] = relationship(back_populates="tenant")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="tenant")
    llm_usage_logs: Mapped[list["LLMUsageLog"]] = relationship(back_populates="tenant")
    webhook_subscriptions: Mapped[list["WebhookSubscription"]] = relationship(back_populates="tenant")


# ============================================================
# 用户模型 (扩展字段)
# ============================================================

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="外部系统用户ID")
    name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="头像URL")
    source: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="注册来源 web/app/wechat/miniprogram")
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="最后活跃时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="users")
    conversations: Mapped[list["Conversation"]] = relationship(back_populates="user")
    tag_links: Mapped[list["CustomerTagLink"]] = relationship(back_populates="user")
    profile: Mapped["CustomerProfile | None"] = relationship(back_populates="user", uselist=False)
    feedbacks: Mapped[list["UserFeedback"]] = relationship(back_populates="user")


# ============================================================
# 会话模型 (已有)
# ============================================================

class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(32), default="web", comment="web / app")
    status: Mapped[ConversationStatus] = mapped_column(SAEnum(ConversationStatus), default=ConversationStatus.ACTIVE)
    sentiment_score: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="最新情感评分 1-5")
    satisfaction_score: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="满意度评分 1-5")
    turn_count: Mapped[int] = mapped_column(Integer, default=0, comment="对话轮数")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True, comment="LLM生成的对话摘要")
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="conversations")
    user: Mapped["User"] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation", order_by="Message.created_at")
    tickets: Mapped[list["Ticket"]] = relationship(back_populates="conversation")
    handoff_records: Mapped[list["HandoffRecord"]] = relationship(back_populates="conversation")
    snapshots: Mapped[list["ConversationSnapshot"]] = relationship(back_populates="conversation")
    quality_score: Mapped["ConversationQualityScore | None"] = relationship(back_populates="conversation", uselist=False)


# ============================================================
# 消息模型 (已有)
# ============================================================

class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(Integer, ForeignKey("conversations.id"), nullable=False)
    role: Mapped[MessageRole] = mapped_column(SAEnum(MessageRole), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="意图类别")
    sub_intent: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sentiment_score: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="本条消息情感评分")
    tool_calls_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="工具调用记录")
    entities_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="提取的实体")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")
    tool_calls: Mapped[list["ToolCall"]] = relationship(back_populates="message")
    feedbacks: Mapped[list["UserFeedback"]] = relationship(back_populates="message")


# ============================================================
# 工具调用记录 (已有)
# ============================================================

class ToolCall(Base):
    __tablename__ = "tool_calls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(Integer, ForeignKey("messages.id"), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    input_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    output_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", comment="pending/success/error")
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    message: Mapped["Message"] = relationship(back_populates="tool_calls")


# ============================================================
# 知识库文档模型 (扩展字段)
# ============================================================

class KnowledgeDoc(Base):
    __tablename__ = "knowledge_docs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    category_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("knowledge_categories.id"), nullable=True, comment="知识分类ID")
    type: Mapped[KnowledgeDocType] = mapped_column(SAEnum(KnowledgeDocType), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="标签列表 JSON 数组")
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=1, comment="当前版本号")
    view_count: Mapped[int] = mapped_column(Integer, default=0, comment="查看次数")
    useful_count: Mapped[int] = mapped_column(Integer, default=0, comment="有用次数")
    useless_count: Mapped[int] = mapped_column(Integer, default=0, comment="无用次数")
    status: Mapped[KnowledgeDocStatus] = mapped_column(SAEnum(KnowledgeDocStatus), default=KnowledgeDocStatus.PENDING)
    embedding_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="knowledge_docs")
    category: Mapped["KnowledgeCategory | None"] = relationship(back_populates="docs")
    chunks: Mapped[list["KnowledgeChunk"]] = relationship(back_populates="doc")
    versions: Mapped[list["KnowledgeDocVersion"]] = relationship(back_populates="doc")
    feedbacks: Mapped[list["KnowledgeFeedback"]] = relationship(back_populates="doc")


# ============================================================
# 知识库分块模型 (已有)
# ============================================================

class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    doc_id: Mapped[int] = mapped_column(Integer, ForeignKey("knowledge_docs.id"), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="Milvus 中对应向量的ID")
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    doc: Mapped["KnowledgeDoc"] = relationship(back_populates="chunks")
    feedbacks: Mapped[list["KnowledgeFeedback"]] = relationship(back_populates="chunk")


# ============================================================
# 工单模型 (已有)
# ============================================================

class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(Integer, ForeignKey("conversations.id"), nullable=False)
    type: Mapped[TicketType] = mapped_column(SAEnum(TicketType), default=TicketType.OTHER)
    priority: Mapped[TicketPriority] = mapped_column(SAEnum(TicketPriority), default=TicketPriority.NORMAL)
    status: Mapped[TicketStatus] = mapped_column(SAEnum(TicketStatus), default=TicketStatus.OPEN)
    assignee_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, comment="坐席ID")
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    conversation: Mapped["Conversation"] = relationship(back_populates="tickets")
    operations: Mapped[list["TicketOperation"]] = relationship(back_populates="ticket", order_by="TicketOperation.created_at")
    sla: Mapped["TicketSLA | None"] = relationship(back_populates="ticket", uselist=False)


# ========================================================================
#                          新 增 表
# ========================================================================

# ============================================================
# 1. 用户域
# ============================================================

# 1.1 用户标签
class CustomerTag(Base):
    __tablename__ = "customer_tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="标签名")
    color: Mapped[str | None] = mapped_column(String(7), nullable=True, comment="标签颜色 #RRGGBB")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="customer_tags")
    tag_links: Mapped[list["CustomerTagLink"]] = relationship(back_populates="tag")


# 1.2 用户-标签关联
class CustomerTagLink(Base):
    __tablename__ = "customer_tag_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    tag_id: Mapped[int] = mapped_column(Integer, ForeignKey("customer_tags.id"), nullable=False)
    source: Mapped[TagSource] = mapped_column(SAEnum(TagSource), default=TagSource.MANUAL)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="tag_links")
    tag: Mapped["CustomerTag"] = relationship(back_populates="tag_links")


# 1.3 用户画像
class CustomerProfile(Base):
    __tablename__ = "customer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    risk_level: Mapped[CustomerRiskLevel] = mapped_column(SAEnum(CustomerRiskLevel), default=CustomerRiskLevel.LOW)
    value_level: Mapped[CustomerValueLevel] = mapped_column(SAEnum(CustomerValueLevel), default=CustomerValueLevel.MEDIUM)
    total_orders: Mapped[int] = mapped_column(Integer, default=0, comment="历史订单数")
    total_spent: Mapped[float] = mapped_column(DECIMAL(12, 2), default=0.00, comment="累计消费金额")
    preferred_channel: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="偏好渠道")
    preferences_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="偏好设置")
    embedding_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="Milvus 用户画像向量ID")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="profile")


# 1.4 人工坐席
class HumanAgent(Base):
    __tablename__ = "human_agents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, comment="关联登录账号")
    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="坐席名称")
    skills: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment='技能标签 ["售前","售后","投诉"]')
    status: Mapped[AgentStatus] = mapped_column(SAEnum(AgentStatus), default=AgentStatus.OFFLINE)
    max_concurrent: Mapped[int] = mapped_column(Integer, default=5, comment="最大同时服务数")
    current_load: Mapped[int] = mapped_column(Integer, default=0, comment="当前服务数")
    avg_rating: Mapped[float] = mapped_column(DECIMAL(3, 2), default=0.00, comment="平均评分")
    total_served: Mapped[int] = mapped_column(Integer, default=0, comment="累计服务量")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="human_agents")
    handoff_records: Mapped[list["HandoffRecord"]] = relationship(back_populates="agent")
    performances: Mapped[list["AgentPerformance"]] = relationship(back_populates="agent")


# 1.5 用户反馈
class UserFeedback(Base):
    __tablename__ = "user_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(Integer, ForeignKey("conversations.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    message_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("messages.id"), nullable=True, comment="评价哪条回复")
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="1-5 评分")
    feedback_type: Mapped[str] = mapped_column(String(32), default="helpful", comment="helpful/not_helpful/harmful")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True, comment="用户评语")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="feedbacks")
    message: Mapped["Message"] = relationship(back_populates="feedbacks")


# ============================================================
# 2. 会话域
# ============================================================

# 2.1 转人工记录
class HandoffRecord(Base):
    __tablename__ = "handoff_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(Integer, ForeignKey("conversations.id"), nullable=False)
    from_type: Mapped[HandoffFromType] = mapped_column(SAEnum(HandoffFromType), default=HandoffFromType.AI)
    reason: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="转接原因")
    priority: Mapped[str] = mapped_column(String(16), default="normal", comment="normal/urgent/critical")
    agent_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("human_agents.id"), nullable=True, comment="接手的坐席")
    status: Mapped[HandoffStatus] = mapped_column(SAEnum(HandoffStatus), default=HandoffStatus.PENDING)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="接单时间")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="结单时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="handoff_records")
    agent: Mapped["HumanAgent"] = relationship(back_populates="handoff_records")


# 2.2 会话快照
class ConversationSnapshot(Base):
    __tablename__ = "conversation_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(Integer, ForeignKey("conversations.id"), nullable=False)
    snapshot_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, comment="快照时间")
    turn_count: Mapped[int] = mapped_column(Integer, default=0, comment="当前轮数")
    intent_chain: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="意图变化链")
    sentiment_trend: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="情感趋势")
    entities_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="累积实体")
    is_resolved: Mapped[bool | None] = mapped_column(Boolean, nullable=True, comment="最终是否解决")

    conversation: Mapped["Conversation"] = relationship(back_populates="snapshots")


# 2.3 会话质量评分
class ConversationQualityScore(Base):
    __tablename__ = "conversation_quality_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(Integer, ForeignKey("conversations.id"), nullable=False, unique=True)
    avg_response_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="平均响应时间")
    first_response_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="首次响应时间")
    resolution_rate: Mapped[float | None] = mapped_column(DECIMAL(5, 2), nullable=True, comment="解决率百分比")
    handoff_count: Mapped[int] = mapped_column(Integer, default=0, comment="转人工次数")
    user_satisfaction: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="用户满意度 1-5")
    ai_effectiveness: Mapped[float | None] = mapped_column(DECIMAL(5, 2), nullable=True, comment="AI 有效性评分")
    scored_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="quality_score")


# ============================================================
# 3. 知识域
# ============================================================

# 3.1 知识分类
class KnowledgeCategory(Base):
    __tablename__ = "knowledge_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("knowledge_categories.id"), nullable=True, comment="父分类ID")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="分类名")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="knowledge_categories")
    docs: Mapped[list["KnowledgeDoc"]] = relationship(back_populates="category")
    children: Mapped[list["KnowledgeCategory"]] = relationship(backref="parent", remote_side=[id])


# 3.2 文档版本历史
class KnowledgeDocVersion(Base):
    __tablename__ = "knowledge_doc_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    doc_id: Mapped[int] = mapped_column(Integer, ForeignKey("knowledge_docs.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, comment="版本号")
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="该版本内容")
    changed_by: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="修改人")
    change_note: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="变更说明")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    doc: Mapped["KnowledgeDoc"] = relationship(back_populates="versions")


# 3.3 知识反馈
class KnowledgeFeedback(Base):
    __tablename__ = "knowledge_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    doc_id: Mapped[int] = mapped_column(Integer, ForeignKey("knowledge_docs.id"), nullable=False)
    chunk_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("knowledge_chunks.id"), nullable=True)
    conversation_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("conversations.id"), nullable=True)
    is_helpful: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="原因")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    doc: Mapped["KnowledgeDoc"] = relationship(back_populates="feedbacks")
    chunk: Mapped["KnowledgeChunk"] = relationship(back_populates="feedbacks")


# 3.4 知识图谱三元组
class KnowledgeGraphTriple(Base):
    __tablename__ = "knowledge_graph_triples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    subject: Mapped[str] = mapped_column(String(256), nullable=False, comment="主体实体")
    predicate: Mapped[str] = mapped_column(String(128), nullable=False, comment="关系")
    object: Mapped[str] = mapped_column(String(256), nullable=False, comment="客体实体")
    weight: Mapped[float] = mapped_column(Float, default=1.0, comment="边权重")
    source: Mapped[KnowledgeGraphSource] = mapped_column(SAEnum(KnowledgeGraphSource), default=KnowledgeGraphSource.MANUAL)
    doc_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("knowledge_docs.id"), nullable=True, comment="来源文档")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="knowledge_graph_triples")


# 3.5 意图训练样本
class IntentSample(Base):
    __tablename__ = "intent_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False, comment="用户原话")
    intent: Mapped[str] = mapped_column(String(64), nullable=False, comment="标注意图")
    sub_intent: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="标注子意图")
    entities_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="标注实体")
    source: Mapped[IntentSampleSource] = mapped_column(SAEnum(IntentSampleSource), default=IntentSampleSource.MANUAL)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="intent_samples")


# ============================================================
# 4. 工单域
# ============================================================

# 4.1 工单操作日志
class TicketOperation(Base):
    __tablename__ = "ticket_operations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(Integer, ForeignKey("tickets.id"), nullable=False)
    operation: Mapped[TicketOperationType] = mapped_column(SAEnum(TicketOperationType), nullable=False)
    operator_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True, comment="操作备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    ticket: Mapped["Ticket"] = relationship(back_populates="operations")


# 4.2 工单 SLA
class TicketSLA(Base):
    __tablename__ = "ticket_slas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(Integer, ForeignKey("tickets.id"), nullable=False, unique=True)
    deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="SLA 截止时间")
    first_response_deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="首次响应截止")
    resolution_deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="解决截止")
    is_breached: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否超时")
    breached_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    response_duration_min: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="实际响应耗时(分)")
    resolution_duration_min: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="实际解决耗时(分)")

    ticket: Mapped["Ticket"] = relationship(back_populates="sla")


# 4.3 自动分配规则
class TicketAutoRule(Base):
    __tablename__ = "ticket_auto_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="规则名称")
    conditions_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="匹配条件")
    target_agent_ids: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="目标坐席ID列表")
    priority: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="ticket_auto_rules")


# ============================================================
# 5. 运营域
# ============================================================

# 5.1 每日运营指标
class DailyMetric(Base):
    __tablename__ = "daily_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    stat_date: Mapped[datetime] = mapped_column(Date, nullable=False, comment="统计日期")
    total_conversations: Mapped[int] = mapped_column(Integer, default=0, comment="总会话数")
    total_messages: Mapped[int] = mapped_column(Integer, default=0, comment="总消息数")
    avg_response_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="平均响应时间")
    first_resolution_rate: Mapped[float | None] = mapped_column(DECIMAL(5, 2), nullable=True, comment="首轮解决率")
    handoff_rate: Mapped[float | None] = mapped_column(DECIMAL(5, 2), nullable=True, comment="转人工率")
    avg_satisfaction: Mapped[float | None] = mapped_column(DECIMAL(3, 2), nullable=True, comment="平均满意度")
    intent_distribution_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="意图分布")
    sentiment_distribution_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="情感分布")
    top_queries_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="热门查询 TOP N")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="daily_metrics")


# 5.2 坐席绩效
class AgentPerformance(Base):
    __tablename__ = "agent_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[int] = mapped_column(Integer, ForeignKey("human_agents.id"), nullable=False)
    stat_date: Mapped[datetime] = mapped_column(Date, nullable=False, comment="统计日期")
    tickets_handled: Mapped[int] = mapped_column(Integer, default=0, comment="处理工单数")
    avg_handle_time_min: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="平均处理时长(分)")
    avg_rating: Mapped[float | None] = mapped_column(DECIMAL(3, 2), nullable=True, comment="平均评分")
    resolution_rate: Mapped[float | None] = mapped_column(DECIMAL(5, 2), nullable=True, comment="解决率")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    agent: Mapped["HumanAgent"] = relationship(back_populates="performances")


# 5.3 告警事件
class AlertEvent(Base):
    __tablename__ = "alert_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False, comment="sentiment_critical/handoff_surge/response_slow/error_rate")
    severity: Mapped[AlertSeverity] = mapped_column(SAEnum(AlertSeverity), default=AlertSeverity.INFO)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    detail_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="详细数据")
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="alert_events")


# ============================================================
# 6. 系统域
# ============================================================

# 6.1 审计日志
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="操作人ID")
    action: Mapped[str] = mapped_column(String(64), nullable=False, comment="操作动作")
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False, comment="资源类型")
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="资源ID")
    detail_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="操作详情")
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="audit_logs")


# 6.2 LLM 调用日志
class LLMUsageLog(Base):
    __tablename__ = "llm_usage_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    conversation_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("conversations.id"), nullable=True)
    model: Mapped[str] = mapped_column(String(64), nullable=False, comment="模型名称")
    purpose: Mapped[LLMPurpose] = mapped_column(SAEnum(LLMPurpose), nullable=False, comment="调用目的")
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost: Mapped[float | None] = mapped_column(DECIMAL(10, 6), nullable=True, comment="预估费用 USD")
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    error_msg: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="llm_usage_logs")


# 6.3 系统配置
class SystemConfig(Base):
    __tablename__ = "system_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=True, comment="NULL=全局配置")
    config_key: Mapped[str] = mapped_column(String(128), nullable=False)
    config_value: Mapped[str] = mapped_column(Text, nullable=False)
    value_type: Mapped[ConfigValueType] = mapped_column(SAEnum(ConfigValueType), default=ConfigValueType.STRING)
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# 6.4 Webhook 订阅
class WebhookSubscription(Base):
    __tablename__ = "webhook_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, comment="ticket.created/ticket.resolved/conversation.closed")
    url: Mapped[str] = mapped_column(String(512), nullable=False, comment="回调 URL")
    secret: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="签名密钥")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_triggered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="webhook_subscriptions")
