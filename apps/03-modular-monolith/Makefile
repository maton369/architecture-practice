ROOT := $(abspath ../..)
export BUILDX_CONFIG := $(ROOT)/.cache/buildx
export LOCAL_UID := $(shell id -u)
export LOCAL_GID := $(shell id -g)
LAB := python3 $(ROOT)/scripts/labctl.py
RUN := $(LAB) tool 03-modular-monolith --

.PHONY: setup dev-image check test coverage bench format sql-check sql-format build up down status destroy inspect backup restore checkpoint rollback erd erd-check init-auth smoke
setup dev-image:
	$(LAB) guard 03-modular-monolith
	@mkdir -p .build/reports
	docker compose -f compose.tools.yaml build dev
check: dev-image
	$(RUN) sh scripts/check.sh
test: dev-image
	$(RUN) cargo nextest run --workspace --locked --offline
	$(RUN) cargo test --doc --workspace --locked --offline
coverage: dev-image
	$(RUN) cargo llvm-cov nextest --workspace --locked --offline --lcov --output-path .build/reports/coverage.lcov
bench: dev-image
	$(RUN) sh -c 'cargo bench -p lab-application --bench checkout --locked --offline > .build/reports/benchmark.txt && cat .build/reports/benchmark.txt'
format: sql-format
	$(RUN) cargo fmt --all
sql-check: dev-image
	$(RUN) sqlfluff lint --config /workspace/.sqlfluff crates/db/migrations docs/schema/ddl.sql
sql-format: dev-image
	$(RUN) sqlfluff fix --config /workspace/.sqlfluff crates/db/migrations
	$(RUN) python3 scripts/schema_docs.py
build:
	$(LAB) guard 03-modular-monolith
	docker compose build app
up down status destroy inspect backup restore checkpoint rollback smoke:
	$(LAB) $@ 03-modular-monolith
# gitleaksもDocker内で実行し、規約の存在だけで合格にしない。
secrets: dev-image
	$(RUN) gitleaks dir --redact --no-banner .
init-auth:
	$(LAB) guard 03-modular-monolith
	docker compose run --rm --no-deps app -mode init-auth

# ER/DDLは同じmigrationをSQLiteへ適用してから生成/照合する。
erd: dev-image
	$(RUN) python3 scripts/schema_docs.py
erd-check: dev-image
	$(RUN) python3 scripts/schema_docs.py --check
