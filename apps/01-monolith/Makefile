ROOT := $(abspath ../..)
# toolchain と build cache を repository の ignore 対象ディレクトリへ集約する。
export GOPATH := $(ROOT)/.cache/go
export GOMODCACHE := $(ROOT)/.cache/go-mod
export GOCACHE := $(ROOT)/.cache/go-build
export GOLANGCI_LINT_CACHE := $(ROOT)/.cache/golangci-lint
export BUILDX_CONFIG := $(ROOT)/.cache/buildx
# Linux CIでもhost所有のreport/schemaへ書けるよう、dev imageの数値UID/GIDを合わせる。
export LOCAL_UID := $(shell id -u)
export LOCAL_GID := $(shell id -g)
FORMAT := $(ROOT)/tools/formatting/node_modules/.bin/prettier --config $(ROOT)/tools/formatting/prettier.json --plugin $(ROOT)/tools/formatting/node_modules/prettier-plugin-go-template/lib/index.js
TOOLS := $(ROOT)/.cache/tools
LAB := python3 $(ROOT)/scripts/labctl.py
RUN := $(LAB) tool 01-monolith --

.PHONY: dev-image coverage bench setup-in-container build-in-container test-in-container check-in-container coverage-in-container bench-in-container erd-in-container erd-check-in-container setup up down destroy status inspect backup restore check build test smoke test-ui checkpoint rollback erd erd-check
setup: dev-image
dev-image:
	$(LAB) guard 01-monolith
	@mkdir -p .build/reports
	docker compose -f compose.tools.yaml build dev
check test coverage bench build erd erd-check: dev-image
	$(RUN) make $@-in-container
setup-in-container:
	python3 $(ROOT)/scripts/setup_go_tools.py
	npm ci --ignore-scripts --no-audit --no-fund --prefix $(ROOT)/tools/formatting --cache $(ROOT)/.cache/npm
up down destroy status inspect backup restore checkpoint rollback:
	$(LAB) $@ 01-monolith
build-in-container:
	mkdir -p .build
	CGO_ENABLED=0 go build -trimpath -o .build/library ./cmd/library
test-in-container: coverage-in-container
erd-in-container:
	PATH="$(TOOLS):$$PATH" go run ./cmd/schema-docs generate
erd-check-in-container:
	PATH="$(TOOLS):$$PATH" go run ./cmd/schema-docs check
# 静的検査・振る舞いの test・依存検査・Tier 1 の静的補助検査を一括実行する。
check-in-container:
	@test -z "$$(gofmt -l cmd internal)" || (echo 'Run gofmt on Go files'; exit 1)
	@format_diff=$$($(TOOLS)/golangci-lint fmt --diff) || exit $$?; test -z "$$format_diff" || (echo "$$format_diff"; exit 1)
	$(FORMAT) --check "internal/web/assets/*"
	go mod tidy -diff
	go vet ./...
	$(TOOLS)/golangci-lint run
	$(MAKE) coverage-in-container
	$(MAKE) bench-in-container
	PATH="$(TOOLS):$$PATH" go run ./cmd/schema-docs check
	$(TOOLS)/gitleaks dir . --redact --no-banner
	go run ./scripts
	python3 $(ROOT)/scripts/check_plan.py
	python3 $(ROOT)/scripts/check_python_docstrings.py $(ROOT)
	python3 -m unittest discover -s $(ROOT)/scripts
	ruff check $(ROOT)
	ruff format --check $(ROOT)
	python3 scripts/check_boundaries.py
	python3 scripts/check_quality_tier.py
smoke:
	python3 scripts/smoke.py
# Playwrightはbrowser containment policyを満たす使い捨てVM内だけで実行する。host実行は禁止。
test-ui: build
	node scripts/playwright_ui.mjs

# race計測とbenchmarkは分け、速度の閾値をCIの合否にしない。
coverage-in-container:
	mkdir -p .build/reports
	rm -f .build/reports/coverage.out .build/reports/coverage.txt .build/reports/coverage.html
	go test -race -shuffle=on -covermode=atomic -coverprofile=.build/reports/coverage.out ./...
	go tool cover -func=.build/reports/coverage.out > .build/reports/coverage.txt
	go tool cover -html=.build/reports/coverage.out -o .build/reports/coverage.html
	cat .build/reports/coverage.txt
bench-in-container:
	mkdir -p .build/reports
	go test -run '^$$' -bench . -benchmem -benchtime=100ms -count=3 ./... > .build/reports/benchmark.txt
	cat .build/reports/benchmark.txt
