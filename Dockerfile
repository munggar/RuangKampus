# Build the React SPA and serve it from the FastAPI application.
FROM node:22-alpine AS frontend-builder
WORKDIR /frontend

COPY frontend/package*.json ./
RUN npm install --no-audit --no-fund

COPY frontend/ ./
ARG VITE_API_BASE_URL=/api/v1
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend/src \
    PORT=10000 \
    ROOM_MEDIA_DIR=/tmp/room-media

WORKDIR /app/backend

COPY backend/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app/backend --shell /usr/sbin/nologin app

COPY --chown=app:app backend/src ./src
COPY --chown=app:app backend/alembic ./alembic
COPY --chown=app:app backend/alembic.ini ./alembic.ini
COPY --from=frontend-builder /frontend/dist /app/static

RUN mkdir -p /tmp/room-media \
    && chown -R app:app /tmp/room-media \
    && test -s /app/static/index.html

USER app
EXPOSE 10000

# Render provides PORT. Apply schema migrations before starting the API.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn ruangkampus.main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
