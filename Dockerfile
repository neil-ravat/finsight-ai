# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183
# Multi-architecture digests pin the exact upstream inputs.
FROM ghcr.io/astral-sh/uv:0.11.0@sha256:e49fde5daf002023f0a2e2643861ce9ca8a8da5b73d0e6db83ef82ff99969baf AS uv
FROM python:3.14.2-slim-bookworm@sha256:e87711ef5c86aaeaa7031718a69db79d334d94c545c709583f651b8185870941 AS base
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 PYTHONPATH=/app/src PATH=/app/.venv/bin:$PATH HOME=/tmp
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY streamlit_app.py ./
COPY assets ./assets
COPY evaluation ./evaluation
COPY scripts ./scripts
COPY reports/evidence/m04-retrieval.json ./reports/evidence/m04-retrieval.json
RUN mkdir -p /data && chown 10001:10001 /data

# Test tools live only in this target, never in the serving image.
FROM base AS test
RUN uv sync --frozen --no-install-project
COPY tests ./tests
CMD ["python", "-m", "pytest", "-q"]

FROM qdrant/qdrant:v1.20.0@sha256:9bfc89f9914fc14876a88c05270685921a55b8877b254a98bcc1cc2f0a424cd2 AS vector-server
RUN mkdir -p /qdrant/storage && chown 10001:10001 /qdrant/storage
USER 10001:10001

FROM base AS runtime
USER 10001:10001
CMD ["python", "-m", "finsight.serve", "api"]
