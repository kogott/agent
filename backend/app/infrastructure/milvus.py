"""
Milvus 向量数据库连接管理
- 4 个 Collection: knowledge_chunks / faq_vectors / conversation_vectors / user_profile_vectors
- 语义相似度检索
"""

from pymilvus import (
    connections,
    Collection,
    FieldSchema,
    CollectionSchema,
    DataType,
    utility,
)
from app.config import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()

# ---- 字段名常量 ----
PRIMARY_FIELD = "id"
VECTOR_FIELD = "embedding"
TEXT_FIELD = "content"
TENANT_FIELD = "tenant_id"
DOC_ID_FIELD = "doc_id"
CHUNK_INDEX_FIELD = "chunk_index"


def connect_milvus() -> None:
    """连接 Milvus 服务"""
    connections.connect(
        alias="default",
        host=settings.MILVUS_HOST,
        port=settings.MILVUS_PORT,
        timeout=3,  # 快速失败，避免阻塞启动
    )
    logger.info("Milvus connected: %s:%s", settings.MILVUS_HOST, settings.MILVUS_PORT)


# ============================================================
# Collection 1: knowledge_chunks — 文档/FAQ 分块向量
# ============================================================

def get_or_create_knowledge_chunks_collection() -> Collection:
    """获取或创建知识库分块 Collection"""
    collection_name = settings.MILVUS_COLLECTION_KNOWLEDGE_CHUNKS

    if utility.has_collection(collection_name):
        return Collection(collection_name)

    fields = [
        FieldSchema(name=PRIMARY_FIELD, dtype=DataType.INT64, is_primary=True, auto_id=True),
        FieldSchema(name=VECTOR_FIELD, dtype=DataType.FLOAT_VECTOR, dim=settings.MILVUS_DIM),
        FieldSchema(name=TEXT_FIELD, dtype=DataType.VARCHAR, max_length=65535),
        FieldSchema(name=TENANT_FIELD, dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name=DOC_ID_FIELD, dtype=DataType.INT64),
        FieldSchema(name=CHUNK_INDEX_FIELD, dtype=DataType.INT32),
        FieldSchema(name="doc_type", dtype=DataType.VARCHAR, max_length=16),
        FieldSchema(name="category_id", dtype=DataType.INT64),
        FieldSchema(name="tags", dtype=DataType.VARCHAR, max_length=1024),
        FieldSchema(name="created_at", dtype=DataType.INT64),
    ]
    schema = CollectionSchema(fields, description="电商客服知识库分块向量集合")
    collection = Collection(collection_name, schema)

    index_params = {
        "metric_type": "COSINE",
        "index_type": "HNSW",
        "params": {"M": 16, "efConstruction": 200},
    }
    collection.create_index(VECTOR_FIELD, index_params)
    collection.load()
    logger.info(f"已创建 Milvus Collection: {collection_name}, 维度: {settings.MILVUS_DIM}")
    return collection


def get_knowledge_chunks_collection() -> Collection:
    """获取已存在的知识库分块 Collection"""
    return Collection(settings.MILVUS_COLLECTION_KNOWLEDGE_CHUNKS)


# ============================================================
# Collection 2: faq_vectors — FAQ 独立向量库 (短文本高精度匹配)
# ============================================================

def get_or_create_faq_collection() -> Collection:
    """获取或创建 FAQ 向量 Collection"""
    collection_name = settings.MILVUS_COLLECTION_FAQ

    if utility.has_collection(collection_name):
        return Collection(collection_name)

    fields = [
        FieldSchema(name=PRIMARY_FIELD, dtype=DataType.INT64, is_primary=True, auto_id=True),
        FieldSchema(name=VECTOR_FIELD, dtype=DataType.FLOAT_VECTOR, dim=settings.MILVUS_DIM),
        FieldSchema(name="question", dtype=DataType.VARCHAR, max_length=2048),
        FieldSchema(name="answer", dtype=DataType.VARCHAR, max_length=65535),
        FieldSchema(name="similar_questions", dtype=DataType.VARCHAR, max_length=65535),
        FieldSchema(name=TENANT_FIELD, dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name="category_id", dtype=DataType.INT64),
        FieldSchema(name="tags", dtype=DataType.VARCHAR, max_length=1024),
        FieldSchema(name="use_count", dtype=DataType.INT64),
        FieldSchema(name="is_active", dtype=DataType.BOOL),
        FieldSchema(name="created_at", dtype=DataType.INT64),
    ]
    schema = CollectionSchema(fields, description="FAQ 向量集合")
    collection = Collection(collection_name, schema)

    # FAQ 短文本更适合内积 (IP) 度量
    index_params = {
        "metric_type": "IP",
        "index_type": "HNSW",
        "params": {"M": 16, "efConstruction": 200},
    }
    collection.create_index(VECTOR_FIELD, index_params)
    collection.load()
    logger.info(f"已创建 Milvus Collection: {collection_name}")
    return collection


def get_faq_collection() -> Collection:
    """获取已存在的 FAQ Collection"""
    return Collection(settings.MILVUS_COLLECTION_FAQ)


# ============================================================
# Collection 3: conversation_vectors — 对话历史向量 (相似问题/FAQ挖掘)
# ============================================================

def get_or_create_conversation_collection() -> Collection:
    """获取或创建对话历史向量 Collection"""
    collection_name = settings.MILVUS_COLLECTION_CONVERSATION

    if utility.has_collection(collection_name):
        return Collection(collection_name)

    fields = [
        FieldSchema(name=PRIMARY_FIELD, dtype=DataType.INT64, is_primary=True, auto_id=True),
        FieldSchema(name=VECTOR_FIELD, dtype=DataType.FLOAT_VECTOR, dim=settings.MILVUS_DIM),
        FieldSchema(name="user_message", dtype=DataType.VARCHAR, max_length=65535),
        FieldSchema(name="intent", dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name="sub_intent", dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name="is_resolved", dtype=DataType.BOOL),
        FieldSchema(name=TENANT_FIELD, dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name="conversation_id", dtype=DataType.INT64),
        FieldSchema(name="created_at", dtype=DataType.INT64),
    ]
    schema = CollectionSchema(fields, description="对话历史向量集合")
    collection = Collection(collection_name, schema)

    index_params = {
        "metric_type": "COSINE",
        "index_type": "HNSW",
        "params": {"M": 16, "efConstruction": 200},
    }
    collection.create_index(VECTOR_FIELD, index_params)
    collection.load()
    logger.info(f"已创建 Milvus Collection: {collection_name}")
    return collection


def get_conversation_collection() -> Collection:
    """获取已存在的对话历史 Collection"""
    return Collection(settings.MILVUS_COLLECTION_CONVERSATION)


# ============================================================
# Collection 4: user_profile_vectors — 用户画像向量 (相似用户/个性化)
# ============================================================

def get_or_create_user_profile_collection() -> Collection:
    """获取或创建用户画像向量 Collection"""
    collection_name = settings.MILVUS_COLLECTION_USER_PROFILE

    if utility.has_collection(collection_name):
        return Collection(collection_name)

    fields = [
        FieldSchema(name=PRIMARY_FIELD, dtype=DataType.INT64, is_primary=True, auto_id=True),
        FieldSchema(name=VECTOR_FIELD, dtype=DataType.FLOAT_VECTOR, dim=settings.MILVUS_DIM),
        FieldSchema(name="user_id", dtype=DataType.INT64),
        FieldSchema(name=TENANT_FIELD, dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name="profile_summary", dtype=DataType.VARCHAR, max_length=65535),
        FieldSchema(name="risk_level", dtype=DataType.VARCHAR, max_length=16),
        FieldSchema(name="value_level", dtype=DataType.VARCHAR, max_length=16),
        FieldSchema(name="updated_at", dtype=DataType.INT64),
    ]
    schema = CollectionSchema(fields, description="用户画像向量集合")
    collection = Collection(collection_name, schema)

    index_params = {
        "metric_type": "COSINE",
        "index_type": "HNSW",
        "params": {"M": 16, "efConstruction": 200},
    }
    collection.create_index(VECTOR_FIELD, index_params)
    collection.load()
    logger.info(f"已创建 Milvus Collection: {collection_name}")
    return collection


def get_user_profile_collection() -> Collection:
    """获取已存在的用户画像 Collection"""
    return Collection(settings.MILVUS_COLLECTION_USER_PROFILE)


# ============================================================
# 统一初始化 — 初始化所有 Collection
# ============================================================

def init_all_collections() -> dict[str, Collection]:
    """初始化所有 Milvus Collection，返回名称→Collection 映射"""
    collections = {}
    for fn in [
        get_or_create_knowledge_chunks_collection,
        get_or_create_faq_collection,
        get_or_create_conversation_collection,
        get_or_create_user_profile_collection,
    ]:
        coll = fn()
        collections[coll.name] = coll
    logger.info(f"Milvus 初始化完成: {len(collections)} 个 Collection 就绪")
    return collections


# ============================================================
# 向后兼容别名
# ============================================================

# 保持旧代码兼容
get_or_create_collection = get_or_create_knowledge_chunks_collection
get_collection = get_knowledge_chunks_collection
