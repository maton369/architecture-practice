ROOT := $(abspath ../..)
TOOLS := docker compose -f compose.tools.yaml
LAB := python3 $(ROOT)/scripts/labctl.py
RUN := $(LAB) tool 02-layered --
export BUILDX_CONFIG := $(ROOT)/.cache/buildx

.PHONY: setup dev-image build check test typecheck lint format up down destroy status inspect backup restore checkpoint rollback smoke erd erd-check pre-commit
setup dev-image:
	$(LAB) guard 02-layered
	$(TOOLS) build dev
build: dev-image
	docker compose build app
test: dev-image
	$(RUN) npm test
typecheck: dev-image
	$(RUN) npm run typecheck
lint: dev-image
	$(RUN) npm run lint
format: dev-image
	docker run --rm --network none --mount type=bind,source=$(CURDIR),target=/source arch-02-layered-dev:local node_modules/.bin/prettier --config /source/.prettierrc.json --write --no-error-on-unmatched-pattern '/source/src/**/*.ts' '/source/tests/**/*.ts' '/source/scripts/*.{ts,mjs}' '/source/*.{json,mjs}' '/source/assets/*.css'
check: dev-image
	$(RUN) sh scripts/check.sh
up down destroy status inspect backup restore checkpoint rollback smoke:
	$(LAB) $@ 02-layered
erd-check: dev-image
	$(RUN) node scripts/schema-docs.ts check
erd: dev-image
	@mkdir -p docs/schema
	@set -eu; schema_temp=$$(mktemp docs/schema/erd.XXXXXX); trap 'rm -f "$$schema_temp"' EXIT INT TERM; $(RUN) node scripts/schema-docs.ts print > "$$schema_temp"; mv "$$schema_temp" docs/schema/erd.md
pre-commit: dev-image
	$(RUN) pre-commit run --config .pre-commit-config.yaml --all-files
