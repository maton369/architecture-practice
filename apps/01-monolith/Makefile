ROOT := $(abspath ../..)
# toolchain と build cache を repository の ignore 対象ディレクトリへ集約する。
export GOPATH := $(ROOT)/.cache/go
export GOMODCACHE := $(ROOT)/.cache/go-mod
export GOCACHE := $(ROOT)/.cache/go-build
export GOLANGCI_LINT_CACHE := $(ROOT)/.cache/golangci-lint
export BUILDX_CONFIG := $(ROOT)/.cache/buildx
FORMAT := $(ROOT)/tools/formatting/node_modules/.bin/prettier --config $(ROOT)/tools/formatting/prettier.json --plugin $(ROOT)/tools/formatting/node_modules/prettier-plugin-go-template/lib/index.js
TOOLS := $(ROOT)/.cache/tools
LAB := python3 $(ROOT)/scripts/labctl.py

.PHONY: setup up down destroy status inspect backup restore check build test smoke test-ui checkpoint rollback erd erd-check
setup:
	python3 $(ROOT)/scripts/setup_go_tools.py
	npm ci --ignore-scripts --no-audit --no-fund --prefix $(ROOT)/tools/formatting --cache $(ROOT)/.cache/npm
up down destroy status inspect backup restore checkpoint rollback:
	$(LAB) $@ 01-monolith
build:
	mkdir -p .build
	CGO_ENABLED=0 go build -trimpath -o .build/library ./cmd/library
test:
	go test -race -shuffle=on ./...
erd:
	PATH="$(TOOLS):$$PATH" go run ./cmd/schema-docs generate
erd-check:
	PATH="$(TOOLS):$$PATH" go run ./cmd/schema-docs check
# 静的検査・振る舞いの test・依存検査・Tier 1 の静的補助検査を一括実行する。
check:
	@test -z "$$(gofmt -l cmd internal)" || (echo 'Run gofmt on Go files'; exit 1)
	@format_diff=$$($(TOOLS)/golangci-lint fmt --diff) || exit $$?; test -z "$$format_diff" || (echo "$$format_diff"; exit 1)
	$(FORMAT) --check "internal/web/assets/*"
	go mod tidy -diff
	go vet ./...
	$(TOOLS)/golangci-lint run
	go test -race -shuffle=on ./...
	PATH="$(TOOLS):$$PATH" go run ./cmd/schema-docs check
	$(TOOLS)/gitleaks dir . --redact --no-banner
	go run ./scripts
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
