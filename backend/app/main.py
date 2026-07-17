"""
FastAPI 应用入口
"""

import sys
import os

# 确保 backend/ 目录在 sys.path 中（兼容 IDE 直接运行和命令行启动）
_backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi import HTTPException
from app.config import get_settings
from app.api.v1.router import api_v1_router
import asyncio
import logging
import mimetypes

# Windows 下修复 .js / .mjs 文件的 MIME 类型识别
# Python 在 Windows 上依赖注册表查找 MIME 类型，.js 常被识别为 text/plain
# 浏览器对 <script type="module"> 强制要求 application/javascript，否则拒绝执行
mimetypes.init()
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("application/javascript", ".jsx")

settings = get_settings()

# 启动时强制校验关键配置
if not settings.DEEPSEEK_API_KEY:
    raise ValueError(
        "DEEPSEEK_API_KEY is required but not set. "
        "Set it via DEEPSEEK_API_KEY environment variable or in .env file."
    )
if not settings.SECRET_KEY:
    raise ValueError(
        "SECRET_KEY is required but not set. "
        "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(32))\""
    )

# 日志配置 — Windows 下强制使用 UTF-8 避免 GBK 编码报错
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=open(sys.stdout.fileno(), mode='w', encoding='utf-8', buffering=1),
)
logger = logging.getLogger(__name__)

STARTUP_TIMEOUT = 3.0  # 基础设施连接超时秒数


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("[START] %s v%s starting...", settings.APP_NAME, settings.APP_VERSION)

    # 连接 Milvus（可选，失败不阻止启动）
    try:
        loop = asyncio.get_running_loop()
        await asyncio.wait_for(
            loop.run_in_executor(None, _connect_milvus),
            timeout=STARTUP_TIMEOUT,
        )
        logger.info("[OK] Milvus connected")
    except (asyncio.TimeoutError, Exception) as e:
        logger.warning("[SKIP] Milvus unavailable: %s", e)

    # 连接 Redis（可选，失败不阻止启动）
    try:
        from app.infrastructure.redis import get_redis_pool
        import redis.asyncio as aioredis
        pool = await get_redis_pool()
        r = aioredis.Redis(connection_pool=pool)
        await asyncio.wait_for(r.ping(), timeout=STARTUP_TIMEOUT)
        logger.info("[OK] Redis connected")
    except (asyncio.TimeoutError, Exception) as e:
        logger.warning("[SKIP] Redis unavailable: %s", e)

    yield

    # 关闭资源
    try:
        from app.infrastructure.redis import close_redis
        await asyncio.wait_for(close_redis(), timeout=5.0)
    except Exception:
        pass
    logger.info("[STOP] %s shut down", settings.APP_NAME)


def _connect_milvus():
    """在独立线程中连接 Milvus"""
    from app.infrastructure.milvus import connect_milvus, get_or_create_collection
    connect_milvus()
    get_or_create_collection()


app = FastAPI(
    title="E-commerce CS Bot",
    description="AI Agent for e-commerce customer service — intent, RAG, tool calling, sentiment, human handoff",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# 请求链路追踪中间件（须在最前面注册）
from app.api.v1.middleware.tracing import TracingMiddleware
app.add_middleware(TracingMiddleware)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(api_v1_router, prefix="/api/v1")

# 导入模型 — 确保 SQLAlchemy Base.metadata 能发现所有表
__import__('app.models', fromlist=['models'])

# 静态文件目录
static_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
_has_frontend = os.path.isdir(static_dir)


@app.get("/health", tags=["System"])
async def health():
    """健康检查"""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


@app.get("/metrics", include_in_schema=False)
async def metrics():
    """Prometheus 监控指标端点"""
    from app.infrastructure.metrics import metrics_endpoint
    return await metrics_endpoint()


# 前端静态文件服务
# 注意：不能用 app.mount("/", StaticFiles(...)) — 它会拦截 /docs /redoc /openapi.json
if _has_frontend:
    from fastapi.responses import FileResponse

    # 1) 挂载 /assets 子目录（JS / CSS bundle 不会与 API 路由冲突）
    assets_dir = os.path.join(static_dir, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="static_assets")

    # 2) 单独服务根路径下的静态文件
    _root_files = [f for f in os.listdir(static_dir)
                   if os.path.isfile(os.path.join(static_dir, f)) and f != "index.html"]

    for _fname in _root_files:
        _fpath = os.path.join(static_dir, _fname)
        # 用闭包参数捕获当前文件名和路径
        def _responder(_p: str = _fpath) -> FileResponse:
            return FileResponse(_p)
        _responder.__name__ = f"serve_{_fname.replace('.', '_')}"
        app.get(f"/{_fname}", include_in_schema=False)(_responder)

    # 3) 根路径返回前端首页
    @app.get("/", include_in_schema=False)
    async def _index() -> FileResponse:
        return FileResponse(os.path.join(static_dir, "index.html"))

    # 4) SPA fallback — 非 API/文档路径全部返回 index.html
    @app.get("/{full_path:path}", include_in_schema=False)
    async def _spa_fallback(full_path: str) -> FileResponse:
        # API 和文档路径不拦截
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json", "metrics")):
            raise HTTPException(status_code=404)
        return FileResponse(os.path.join(static_dir, "index.html"))

else:
    @app.get("/", tags=["System"])
    async def root():
        return {
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "status": "running",
            "docs": "/docs",
            "api_prefix": "/api/v1",
            "frontend_available": False,
            "tip": "Visit /docs for Swagger API documentation",
        }


if __name__ == "__main__":
    import uvicorn
    print(f"E-commerce CS Bot v{settings.APP_VERSION}")
    print(f"  Frontend:  http://localhost:{settings.PORT}")
    print(f"  API Docs:  http://localhost:{settings.PORT}/docs")
    print(f"  Health:    http://localhost:{settings.PORT}/health")
    uvicorn.run(
        app,               # 直接传 app 对象（兼容 IDE 直接运行）
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
