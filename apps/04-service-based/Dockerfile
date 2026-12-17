# Pythonの実行/開発を固定し、app依存をホストへ導入しない。
FROM ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f AS scanner
FROM python:3.14.11-slim-bookworm@sha256:b295aff0442bf828c71e01c8e6f4eab2076635fd84acc31099132efda6baffb7 AS base
RUN pip install --no-cache-dir uv==0.13.13
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never UV_CACHE_DIR=/tmp/uv-cache
WORKDIR /app
COPY apps/04-service-based/pyproject.toml apps/04-service-based/uv.lock ./

FROM base AS dev
ARG DEV_UID=1000
ARG DEV_GID=1000
RUN uv sync --locked \
    && apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && chown -R ${DEV_UID}:${DEV_GID} /tmp/uv-cache
COPY --from=scanner /usr/bin/gitleaks /usr/local/bin/gitleaks
ENV PATH="/opt/venv/bin:${PATH}" PYTHONPATH=/workspace/apps/04-service-based/src PYTHONDONTWRITEBYTECODE=1
WORKDIR /workspace/apps/04-service-based
USER ${DEV_UID}:${DEV_GID}

FROM base AS runtime
RUN uv sync --locked --no-dev
ENV PATH="/opt/venv/bin:${PATH}" PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
EXPOSE 8080

FROM runtime AS hr
COPY apps/04-service-based/src/workforce/__init__.py apps/04-service-based/src/workforce/cli.py /app/src/workforce/
COPY apps/04-service-based/src/workforce/common /app/src/workforce/common
COPY apps/04-service-based/src/workforce/hr /app/src/workforce/hr
COPY apps/04-service-based/migrations /app/migrations
CMD ["python", "-m", "workforce.cli", "serve", "hr"]

FROM runtime AS attendance
COPY apps/04-service-based/src/workforce/__init__.py apps/04-service-based/src/workforce/cli.py /app/src/workforce/
COPY apps/04-service-based/src/workforce/common /app/src/workforce/common
COPY apps/04-service-based/src/workforce/attendance /app/src/workforce/attendance
COPY apps/04-service-based/migrations /app/migrations
CMD ["python", "-m", "workforce.cli", "serve", "attendance"]
