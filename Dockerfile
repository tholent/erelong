# syntax=docker/dockerfile:1

# One image for the whole app: the web app is built here and FastAPI serves it, so Node is needed
# at build time only. Built for linux/amd64 and linux/arm64 (ADR-010).

FROM node:26-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json web/.npmrc ./
RUN npm ci --no-fund --no-audit
COPY web/vite.config.ts web/tsconfig.json ./
COPY web/src ./src
COPY web/static ./static
RUN npm run build

FROM python:3.14-slim AS backend
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.14-slim
ARG GIT_COMMIT=unknown
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    ERELONG_DATA_DIR=/data \
    ERELONG_WEB_DIR=/app/web \
    ERELONG_GIT_COMMIT=${GIT_COMMIT}
RUN useradd --system --uid 10001 --home-dir /nonexistent --no-create-home erelong \
    && mkdir /data && chown erelong /data
COPY --from=backend /app/.venv /app/.venv
COPY --from=web /web/build /app/web
USER erelong
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"]
CMD ["erelong", "serve"]
