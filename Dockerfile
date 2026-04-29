# syntax=docker/dockerfile:1.7

############################
# Stage 1: build the SPA
############################
FROM node:20-alpine AS frontend
WORKDIR /web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/ ./
RUN npm run build

############################
# Stage 2: install Python deps
############################
FROM python:3.11-slim AS pydeps
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml requirements.txt ./
COPY src/ ./src/
RUN pip install --upgrade pip && pip install ".[langchain,chroma,ingest,server]"

############################
# Stage 3: runtime
############################
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 \
    ARCS_HOST=0.0.0.0 \
    ARCS_PORT=8000 \
    CONTAINER=true

RUN useradd --system --create-home --shell /usr/sbin/nologin arcs

WORKDIR /app
COPY --from=pydeps /usr/local /usr/local
COPY src/ ./src/
COPY pyproject.toml requirements.txt ./
COPY --from=frontend /web/dist ./web/

# Persistent runtime data lives under /app/runtime so it can be mounted.
RUN mkdir -p /app/runtime/Libraries /app/runtime/Outputs /app/runtime/chroma_db \
    && chown -R arcs:arcs /app

USER arcs
EXPOSE 8000
CMD ["arcs-server"]
