# ---- Build Stage (前端构建) ----
FROM node:20-alpine AS frontend-build

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- Runtime Stage ----
FROM python:3.12-slim

WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 后端代码
COPY backend/ .

# 前端静态资源 (从构建阶段复制)
COPY --from=frontend-build /frontend/dist /app/static

# 暴露端口
EXPOSE 8000

# 启动前运行数据库迁移
COPY backend/alembic.ini ./
COPY backend/alembic/ ./alembic/

# 启动脚本：先迁移，再启动服务
RUN echo '#!/bin/sh\nset -e\ncd /app\necho "Running database migrations..."\npython -m alembic upgrade head || echo "Migration skipped (DB may not be ready)"\necho "Starting application..."\nexec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4' > /app/start.sh \
    && chmod +x /app/start.sh

CMD ["/app/start.sh"]
