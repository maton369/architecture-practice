# syntax=docker/dockerfile:1
# Nodeとscannerはarm64/amd64を含むmanifest digestで固定する。
FROM ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f AS scanner
FROM node:26.12.1-bookworm-slim@sha256:88e480776c6149ff1d098cd304f44bf18057fb5d284a3329b78162d29821e28c AS dependencies
WORKDIR /workspace/apps/02-layered
COPY apps/02-layered/package.json apps/02-layered/package-lock.json apps/02-layered/.npmrc ./
# npm ciはlockどおりに導入し、ignore-scriptsで依存のlifecycle scriptを実行しない。
RUN --mount=type=cache,target=/root/.npm npm ci --ignore-scripts --no-audit --no-fund

# 品質toolもコンテナ内だけに置き、ホストのNode/Python packageへ依存しない。
FROM dependencies AS dev
USER root
COPY apps/02-layered/tools-requirements.txt /tmp/quality-requirements.txt
RUN apt-get update \
    && apt-get install -y --no-install-recommends make python3 python3-venv git ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/quality \
    && /opt/quality/bin/pip install --no-cache-dir -r /tmp/quality-requirements.txt
COPY --from=scanner /usr/bin/gitleaks /usr/local/bin/gitleaks
COPY --chown=1000:1000 . /workspace
RUN chown -R 1000:1000 /workspace
ENV PATH="/opt/quality/bin:${PATH}" RUFF_NO_CACHE=true PYTHONDONTWRITEBYTECODE=1
USER 1000:1000
CMD ["npm", "run", "check"]

# multi-stage buildでdevDependenciesをruntimeから分離し、実行時にcompilerを必要としない。
FROM dependencies AS production-dependencies
RUN npm prune --omit=dev --ignore-scripts --no-audit --no-fund

FROM dependencies AS build
COPY apps/02-layered/tsconfig.json apps/02-layered/tsconfig.build.json ./
COPY apps/02-layered/src ./src
RUN npm run build

# 最終imageへcompiler・lint・test・ソースコードは入れない。
FROM node:26.12.1-bookworm-slim@sha256:88e480776c6149ff1d098cd304f44bf18057fb5d284a3329b78162d29821e28c AS runtime
WORKDIR /app
COPY --from=production-dependencies /workspace/apps/02-layered/node_modules ./node_modules
COPY --from=build /workspace/apps/02-layered/.build ./.build
COPY apps/02-layered/package.json ./
COPY apps/02-layered/assets ./assets
COPY apps/02-layered/src/repository/migrations ./.build/repository/migrations
RUN mkdir /data && chown 1000:1000 /data
USER 1000:1000
ENV NODE_ENV=production DATA_DIR=/data HTTP_HOST=0.0.0.0 HTTP_PORT=8080 PUBLIC_ORIGIN=http://127.0.0.1:18002
EXPOSE 8080
ENTRYPOINT ["node", ".build/cmd/directory.js"]
