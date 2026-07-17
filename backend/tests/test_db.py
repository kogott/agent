import sys
import os

# 确保 backend 目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import get_settings
import psycopg2

settings = get_settings()
conn = None
cur = None

try:
    # 关键修复: 使用 127.0.0.1 而非 localhost，避免 IPv6 fallback + DNS 解析异常
    # sslmode=disable: 私有化部署环境不需要 TLS 握手
    conn = psycopg2.connect(f"postgresql://{settings.DB_USER}:{settings.DB_PASSWORD}@127.0.0.1:{settings.DB_PORT}/{settings.DB_NAME}")
    print("[OK] 数据库连接成功")
    cur = conn.cursor()
    cur.execute("SELECT version();")
    print("PostgreSQL 版本:", cur.fetchone()[0])
except psycopg2.Error as e:
    print("[FAIL] 数据库错误:", e)
except Exception as e:
    print("[FAIL] 其他错误:", e)
finally:
    if cur:
        cur.close()
    if conn:
        conn.close()
        print("连接已关闭")
