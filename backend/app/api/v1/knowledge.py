"""
知识库 API
- POST /knowledge/upload    上传文档/FAQ
- GET  /knowledge/search    知识库检索测试
- GET  /knowledge/docs      文档列表
- DELETE /knowledge/docs/{id}  删除文档
"""

import json
import logging
from fastapi import APIRouter, Body, UploadFile, File, Query, Depends
from pydantic import BaseModel, Field
from app.engine.knowledge.loader import loader, Chunk
from app.engine.knowledge.rag import rag_engine
from app.api.v1.deps import TenantID, AuthContext

logger = logging.getLogger(__name__)
router = APIRouter()


class FAQItem(BaseModel):
    question: str
    answer: str


class FAQUploadRequest(BaseModel):
    """FAQ 上传请求"""
    faq_pairs: list[FAQItem] = Field(..., min_length=1, max_length=500)
    doc_id: str | None = Field(None, description="文档ID，不填自动生成")


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


@router.post("/upload", summary="上传知识文档")
async def upload_knowledge(
    file: UploadFile = File(...),
    tenant_id: TenantID = "default",
):
    """
    上传知识文档（支持 txt, md, json），自动分块并向量化入库
    """
    import tempfile
    import os

    # 保存上传文件
    content = await file.read()
    text = content.decode("utf-8")

    # 生成 doc_id
    doc_id = file.filename.rsplit(".", 1)[0] if file.filename else f"doc_{hash(text) % 10000}"

    # 分块
    if file.filename and file.filename.endswith(".json"):
        try:
            data = json.loads(text)
            if isinstance(data, list) and data and "question" in data[0]:
                chunks = loader.load_faq(data, doc_id)
            else:
                chunks = loader.load_text(text, doc_id, file.filename)
        except json.JSONDecodeError:
            chunks = loader.load_text(text, doc_id, file.filename)
    else:
        chunks = loader.load_text(text, doc_id, file.filename)

    # TODO: 向量化入库到 Milvus（Phase 2 完成后启用）
    # await _insert_to_milvus(chunks, tenant_id)

    return {
        "success": True,
        "doc_id": doc_id,
        "file_name": file.filename,
        "chunk_count": len(chunks),
        "message": f"文档已分块为 {len(chunks)} 个片段，等待向量化入库",
    }


@router.post("/upload_faq", summary="批量上传FAQ")
async def upload_faq(
    request: FAQUploadRequest = Body(...),
    tenant_id: TenantID = "default",
):
    """批量上传 FAQ 问答对"""
    doc_id = request.doc_id or f"faq_{hash(str(request.faq_pairs)) % 10000}"
    faq_list = [{"question": f.question, "answer": f.answer} for f in request.faq_pairs]
    chunks = loader.load_faq(faq_list, doc_id)

    return {
        "success": True,
        "doc_id": doc_id,
        "faq_count": len(request.faq_pairs),
        "chunk_count": len(chunks),
        "message": f"已加载 {len(request.faq_pairs)} 条FAQ，等待向量化入库",
    }


@router.post("/search", summary="知识库检索")
async def search_knowledge(
    request: SearchRequest = Body(...),
    tenant_id: TenantID = "default",
):
    """
    知识库检索（测试用）
    返回 Top-K 相关文档片段及评分
    """
    from app.engine.knowledge.retriever import retriever
    results = await retriever.search(request.query, tenant_id, top_k=request.top_k)

    return {
        "query": request.query,
        "total_hits": len(results),
        "results": [
            {
                "content": r.content[:200] + "..." if len(r.content) > 200 else r.content,
                "score": round(r.score, 4),
                "vector_score": round(r.vector_score, 4),
                "keyword_score": round(r.keyword_score, 4),
                "title": r.title,
            }
            for r in results
        ],
    }
