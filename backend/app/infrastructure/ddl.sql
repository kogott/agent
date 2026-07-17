-- ======================================================================
-- 电商客服 Agent 系统 — 完整 DDL (PostgreSQL)
-- 6 域: 用户域 │ 会话域 │ 知识域 │ 工单域 │ 运营域 │ 系统域
-- 生成自 SQLAlchemy 模型: app/models/all.py
-- ======================================================================

-- ======================================================================
-- 枚举类型
-- ======================================================================

DO $$ BEGIN
    CREATE TYPE tenant_type AS ENUM ('enterprise', 'business_line');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE conversation_status AS ENUM ('active', 'pending_handoff', 'human', 'closed');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE message_role AS ENUM ('user', 'assistant', 'system', 'tool', 'human_agent');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE ticket_type AS ENUM ('complaint', 'after_sales', 'consultation', 'other');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE ticket_status AS ENUM ('open', 'in_progress', 'waiting_user', 'resolved', 'closed');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE ticket_priority AS ENUM ('low', 'normal', 'urgent', 'critical');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE knowledge_doc_type AS ENUM ('doc', 'faq');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE knowledge_doc_status AS ENUM ('pending', 'processing', 'ready', 'failed');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- 新增枚举
DO $$ BEGIN
    CREATE TYPE customer_value_level AS ENUM ('low', 'medium', 'high', 'vip');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE customer_risk_level AS ENUM ('low', 'medium', 'high');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE tag_source AS ENUM ('auto', 'manual', 'rule');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE agent_status AS ENUM ('online', 'offline', 'busy', 'away');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE handoff_from_type AS ENUM ('ai', 'agent');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE handoff_status AS ENUM ('pending', 'accepted', 'rejected', 'timeout');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE knowledge_graph_source AS ENUM ('manual', 'llm_extract');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE intent_sample_source AS ENUM ('manual', 'auto_collect');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE ticket_operation_type AS ENUM ('create', 'assign', 'update', 'resolve', 'close', 'reopen');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE alert_severity AS ENUM ('info', 'warning', 'critical');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE llm_purpose AS ENUM ('intent', 'sentiment', 'summary', 'chat', 'embedding');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE config_value_type AS ENUM ('string', 'int', 'float', 'bool', 'json');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;


-- ======================================================================
-- 1. 核心表 (已有)
-- ======================================================================

CREATE TABLE IF NOT EXISTS tenants (
    id SERIAL PRIMARY KEY,
    name VARCHAR(128) NOT NULL,
    type tenant_type NOT NULL,
    parent_id INTEGER REFERENCES tenants(id),
    config_json JSONB,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    external_id VARCHAR(128),
    name VARCHAR(64),
    phone VARCHAR(20),
    avatar_url VARCHAR(512),
    source VARCHAR(32),
    metadata_json JSONB,
    last_active_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS conversations (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    channel VARCHAR(32) DEFAULT 'web',
    status conversation_status DEFAULT 'active',
    sentiment_score INTEGER,
    satisfaction_score INTEGER,
    turn_count INTEGER DEFAULT 0,
    summary TEXT,
    metadata_json JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    role message_role NOT NULL,
    content TEXT NOT NULL,
    intent VARCHAR(64),
    sub_intent VARCHAR(64),
    sentiment_score INTEGER,
    tool_calls_json JSONB,
    entities_json JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tool_calls (
    id SERIAL PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    tool_name VARCHAR(64) NOT NULL,
    input_json JSONB,
    output_json JSONB,
    status VARCHAR(32) DEFAULT 'pending',
    duration_ms INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS knowledge_categories (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    parent_id INTEGER REFERENCES knowledge_categories(id),
    name VARCHAR(128) NOT NULL,
    description TEXT,
    sort_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS knowledge_docs (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    category_id INTEGER REFERENCES knowledge_categories(id),
    type knowledge_doc_type NOT NULL,
    title VARCHAR(256) NOT NULL,
    content TEXT NOT NULL,
    tags JSONB,
    chunk_count INTEGER DEFAULT 0,
    version INTEGER DEFAULT 1,
    view_count INTEGER DEFAULT 0,
    useful_count INTEGER DEFAULT 0,
    useless_count INTEGER DEFAULT 0,
    status knowledge_doc_status DEFAULT 'pending',
    embedding_model VARCHAR(64),
    metadata_json JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id SERIAL PRIMARY KEY,
    doc_id INTEGER NOT NULL REFERENCES knowledge_docs(id),
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding_id INTEGER,
    metadata_json JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tickets (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    type ticket_type DEFAULT 'other',
    priority ticket_priority DEFAULT 'normal',
    status ticket_status DEFAULT 'open',
    assignee_id INTEGER REFERENCES users(id),
    title VARCHAR(256) NOT NULL,
    summary TEXT,
    resolution TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    resolved_at TIMESTAMP
);


-- ======================================================================
-- 2. 用户域 新增
-- ======================================================================

CREATE TABLE IF NOT EXISTS customer_tags (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    name VARCHAR(64) NOT NULL,
    color VARCHAR(7),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS customer_tag_links (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    tag_id INTEGER NOT NULL REFERENCES customer_tags(id),
    source tag_source DEFAULT 'manual',
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS customer_profiles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id),
    risk_level customer_risk_level DEFAULT 'low',
    value_level customer_value_level DEFAULT 'medium',
    total_orders INTEGER DEFAULT 0,
    total_spent DECIMAL(12,2) DEFAULT 0.00,
    preferred_channel VARCHAR(32),
    preferences_json JSONB,
    embedding_id INTEGER,
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS human_agents (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    user_id INTEGER REFERENCES users(id),
    name VARCHAR(64) NOT NULL,
    skills JSONB,
    status agent_status DEFAULT 'offline',
    max_concurrent INTEGER DEFAULT 5,
    current_load INTEGER DEFAULT 0,
    avg_rating DECIMAL(3,2) DEFAULT 0.00,
    total_served INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_feedback (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    message_id INTEGER REFERENCES messages(id),
    rating INTEGER,
    feedback_type VARCHAR(32) DEFAULT 'helpful',
    comment TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);


-- ======================================================================
-- 3. 会话域 新增
-- ======================================================================

CREATE TABLE IF NOT EXISTS handoff_records (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    from_type handoff_from_type DEFAULT 'ai',
    reason VARCHAR(128),
    priority VARCHAR(16) DEFAULT 'normal',
    agent_id INTEGER REFERENCES human_agents(id),
    status handoff_status DEFAULT 'pending',
    accepted_at TIMESTAMP,
    resolved_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS conversation_snapshots (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    snapshot_at TIMESTAMP DEFAULT NOW(),
    turn_count INTEGER DEFAULT 0,
    intent_chain JSONB,
    sentiment_trend JSONB,
    entities_json JSONB,
    is_resolved BOOLEAN
);

CREATE TABLE IF NOT EXISTS conversation_quality_scores (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL UNIQUE REFERENCES conversations(id),
    avg_response_time_ms INTEGER,
    first_response_time_ms INTEGER,
    resolution_rate DECIMAL(5,2),
    handoff_count INTEGER DEFAULT 0,
    user_satisfaction INTEGER,
    ai_effectiveness DECIMAL(5,2),
    scored_at TIMESTAMP DEFAULT NOW()
);


-- ======================================================================
-- 4. 知识域 新增
-- ======================================================================

CREATE TABLE IF NOT EXISTS knowledge_doc_versions (
    id SERIAL PRIMARY KEY,
    doc_id INTEGER NOT NULL REFERENCES knowledge_docs(id),
    version INTEGER NOT NULL,
    content TEXT NOT NULL,
    changed_by VARCHAR(64),
    change_note VARCHAR(256),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS knowledge_feedback (
    id SERIAL PRIMARY KEY,
    doc_id INTEGER NOT NULL REFERENCES knowledge_docs(id),
    chunk_id INTEGER REFERENCES knowledge_chunks(id),
    conversation_id INTEGER REFERENCES conversations(id),
    is_helpful BOOLEAN NOT NULL,
    reason VARCHAR(256),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS knowledge_graph_triples (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    subject VARCHAR(256) NOT NULL,
    predicate VARCHAR(128) NOT NULL,
    object VARCHAR(256) NOT NULL,
    weight FLOAT DEFAULT 1.0,
    source knowledge_graph_source DEFAULT 'manual',
    doc_id INTEGER REFERENCES knowledge_docs(id),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS intent_samples (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    text TEXT NOT NULL,
    intent VARCHAR(64) NOT NULL,
    sub_intent VARCHAR(64),
    entities_json JSONB,
    source intent_sample_source DEFAULT 'manual',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);


-- ======================================================================
-- 5. 工单域 新增
-- ======================================================================

CREATE TABLE IF NOT EXISTS ticket_operations (
    id SERIAL PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    operation ticket_operation_type NOT NULL,
    operator_id INTEGER REFERENCES users(id),
    from_status VARCHAR(32),
    to_status VARCHAR(32),
    comment TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ticket_slas (
    id SERIAL PRIMARY KEY,
    ticket_id INTEGER NOT NULL UNIQUE REFERENCES tickets(id),
    deadline TIMESTAMP,
    first_response_deadline TIMESTAMP,
    resolution_deadline TIMESTAMP,
    is_breached BOOLEAN DEFAULT FALSE,
    breached_at TIMESTAMP,
    response_duration_min INTEGER,
    resolution_duration_min INTEGER
);

CREATE TABLE IF NOT EXISTS ticket_auto_rules (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    name VARCHAR(128) NOT NULL,
    conditions_json JSONB,
    target_agent_ids JSONB,
    priority INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);


-- ======================================================================
-- 6. 运营域 新增
-- ======================================================================

CREATE TABLE IF NOT EXISTS daily_metrics (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    stat_date DATE NOT NULL,
    total_conversations INTEGER DEFAULT 0,
    total_messages INTEGER DEFAULT 0,
    avg_response_time_ms INTEGER,
    first_resolution_rate DECIMAL(5,2),
    handoff_rate DECIMAL(5,2),
    avg_satisfaction DECIMAL(3,2),
    intent_distribution_json JSONB,
    sentiment_distribution_json JSONB,
    top_queries_json JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS agent_performance (
    id SERIAL PRIMARY KEY,
    agent_id INTEGER NOT NULL REFERENCES human_agents(id),
    stat_date DATE NOT NULL,
    tickets_handled INTEGER DEFAULT 0,
    avg_handle_time_min INTEGER,
    avg_rating DECIMAL(3,2),
    resolution_rate DECIMAL(5,2),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS alert_events (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    alert_type VARCHAR(64) NOT NULL,
    severity alert_severity DEFAULT 'info',
    title VARCHAR(256) NOT NULL,
    detail_json JSONB,
    is_resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);


-- ======================================================================
-- 7. 系统域 新增
-- ======================================================================

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    actor_id INTEGER,
    action VARCHAR(64) NOT NULL,
    resource_type VARCHAR(64) NOT NULL,
    resource_id VARCHAR(128),
    detail_json JSONB,
    ip_address VARCHAR(45),
    user_agent VARCHAR(512),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS llm_usage_logs (
    id BIGSERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    conversation_id INTEGER REFERENCES conversations(id),
    model VARCHAR(64) NOT NULL,
    purpose llm_purpose NOT NULL,
    prompt_tokens INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    total_tokens INTEGER DEFAULT 0,
    latency_ms INTEGER,
    cost DECIMAL(10,6),
    success BOOLEAN DEFAULT TRUE,
    error_msg VARCHAR(512),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS system_configs (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES tenants(id),
    config_key VARCHAR(128) NOT NULL,
    config_value TEXT NOT NULL,
    value_type config_value_type DEFAULT 'string',
    description VARCHAR(256),
    updated_by VARCHAR(64),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS webhook_subscriptions (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    event_type VARCHAR(64) NOT NULL,
    url VARCHAR(512) NOT NULL,
    secret VARCHAR(256),
    is_active BOOLEAN DEFAULT TRUE,
    last_triggered_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);


-- ======================================================================
-- 索引
-- ======================================================================

-- 用户域
CREATE INDEX IF NOT EXISTS idx_users_tenant ON users(tenant_id);
CREATE INDEX IF NOT EXISTS idx_users_external ON users(tenant_id, external_id);
CREATE INDEX IF NOT EXISTS idx_customer_profiles_user ON customer_profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_customer_tag_links_user ON customer_tag_links(user_id);
CREATE INDEX IF NOT EXISTS idx_human_agents_tenant ON human_agents(tenant_id);
CREATE INDEX IF NOT EXISTS idx_human_agents_status ON human_agents(status);

-- 会话域
CREATE INDEX IF NOT EXISTS idx_conversations_tenant ON conversations(tenant_id);
CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_status ON conversations(status);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_messages_created ON messages(conversation_id, created_at);
CREATE INDEX IF NOT EXISTS idx_handoff_records_conv ON handoff_records(conversation_id);
CREATE INDEX IF NOT EXISTS idx_handoff_records_agent ON handoff_records(agent_id);

-- 知识域
CREATE INDEX IF NOT EXISTS idx_knowledge_docs_tenant ON knowledge_docs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_docs_category ON knowledge_docs(category_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_docs_status ON knowledge_docs(status);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_doc ON knowledge_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_graph_tenant ON knowledge_graph_triples(tenant_id);
CREATE INDEX IF NOT EXISTS idx_intent_samples_tenant ON intent_samples(tenant_id);

-- 工单域
CREATE INDEX IF NOT EXISTS idx_tickets_conv ON tickets(conversation_id);
CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_assignee ON tickets(assignee_id);
CREATE INDEX IF NOT EXISTS idx_ticket_operations_ticket ON ticket_operations(ticket_id);

-- 运营域
CREATE INDEX IF NOT EXISTS idx_daily_metrics_tenant_date ON daily_metrics(tenant_id, stat_date);
CREATE UNIQUE INDEX IF NOT EXISTS idx_daily_metrics_unique ON daily_metrics(tenant_id, stat_date);
CREATE INDEX IF NOT EXISTS idx_agent_performance_agent_date ON agent_performance(agent_id, stat_date);
CREATE INDEX IF NOT EXISTS idx_alert_events_tenant ON alert_events(tenant_id);

-- 系统域
CREATE INDEX IF NOT EXISTS idx_audit_logs_tenant ON audit_logs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON audit_logs(action);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_llm_usage_logs_tenant ON llm_usage_logs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_llm_usage_logs_purpose ON llm_usage_logs(purpose);
CREATE INDEX IF NOT EXISTS idx_system_configs_key ON system_configs(config_key);
CREATE INDEX IF NOT EXISTS idx_system_configs_tenant_key ON system_configs(tenant_id, config_key);
