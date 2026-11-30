# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183
# Multi-architecture digests pin the exact upstream inputs.
FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM python:3.14.10-slim-trixie@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS base
# Apply the remaining published high-severity fix without a broad dist-upgrade.
# HTTPS also avoids the APT HTTP transport attack precondition during installation.
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends libzstd1=1.5.7+dfsg-1+deb13u1 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.14/ensurepip
ENV UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 PYTHONPATH=/app/src PATH=/app/.venv/bin:$PATH HOME=/tmp
WORKDIR /app

FROM base AS dependencies
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM base AS application
COPY --from=dependencies /app/.venv /app/.venv
COPY src ./src
COPY streamlit_app.py ./
COPY .streamlit/config.toml ./.streamlit/config.toml
COPY assets ./assets
COPY evaluation ./evaluation
COPY scripts ./scripts
COPY reports/evidence/m04-retrieval.json ./reports/evidence/m04-retrieval.json
RUN mkdir -p /data && chown 10001:10001 /data

# Test tools live only in this target, never in the serving image.
FROM application AS test
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
COPY tests ./tests
CMD ["python", "-m", "pytest", "-q"]

FROM qdrant/qdrant:v1.20.2@sha256:d277592721d2e3b73f9b797b53cf05e6a5bb2134f6d13fdbda4ca51782afbcac AS vector-server
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        libzstd1=1.5.7+dfsg-1+deb13u1 zlib1g=1:1.3.dfsg+really1.3.1-1+deb13u1 \
    && rm -rf /var/lib/apt/lists/* /qdrant/static \
    && mkdir -p /qdrant/storage && chown 10001:10001 /qdrant/storage
# The unused dashboard is removed in full; the Rust binary's SBOM is preserved.
USER 10001:10001

FROM application AS runtime
USER 10001:10001
CMD ["python", "-m", "finsight.serve", "api"]
