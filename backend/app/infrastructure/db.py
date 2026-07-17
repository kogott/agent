"""
PostgreSQL 数据库连接管理
- 异步引擎 (asyncpg) 供 FastAPI 使用
- 同步引擎 (psycopg2) 供 Alembic 迁移使用
"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.config import get_settings

settings = get_settings()

# 异步引擎 — 显式指定 client_encoding 解决 Windows 编码协商问题
async_engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    connect_args={
        "server_settings": {"client_encoding": "UTF8"},
    },
)

# 异步会话工厂
async_session_factory = async_sessionmaker(
    async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """SQLAlchemy 声明基类"""
    pass


async def get_db() -> AsyncSession:
    """FastAPI 依赖 — 获取数据库会话"""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """初始化数据库表（开发环境使用，生产使用 Alembic）"""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
