ROOT := $(abspath ../..)
export BUILDX_CONFIG := $(ROOT)/.cache/buildx
export LOCAL_UID := $(shell id -u)
export LOCAL_GID := $(shell id -g)
LAB := python3 $(ROOT)/scripts/labctl.py
RUN := $(LAB) tool 04-service-based --

.PHONY: setup check test bench format sql-check sql-format erd erd-check secrets local-secrets init-auth inspect smoke backup restore checkpoint rollback build up down status destroy
setup:
	$(LAB) guard 04-service-based
	docker compose -f compose.tools.yaml build dev
check: setup
	@mkdir -p .build/reports
	$(RUN) sh scripts/check.sh
test: setup
	$(RUN) pytest
bench: setup
	$(RUN) python scripts/benchmark.py
format: setup
	$(RUN) ruff format src tests scripts
sql-check: setup
	$(RUN) sqlfluff lint --config .sqlfluff migrations
sql-format: setup
	$(RUN) sqlfluff fix --config .sqlfluff migrations
	$(RUN) python scripts/schema_docs.py
erd: setup
	$(RUN) python scripts/schema_docs.py
erd-check: setup
	$(RUN) python scripts/schema_docs.py --check
secrets: setup
	$(RUN) gitleaks dir --redact --no-banner .
local-secrets: setup
	$(RUN) python -m workforce.cli secrets
init-auth:
	docker compose exec hr python -m workforce.cli init-auth
inspect smoke backup restore checkpoint rollback:
	$(LAB) $@ 04-service-based
build: local-secrets
	$(LAB) guard 04-service-based
	docker compose build
up: local-secrets
	$(LAB) up 04-service-based
down status destroy:
	$(LAB) $@ 04-service-based
