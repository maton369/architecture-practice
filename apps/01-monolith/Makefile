ROOT := $(abspath ../..)
export GOPATH := $(ROOT)/.cache/go
export GOMODCACHE := $(ROOT)/.cache/go-mod
export GOCACHE := $(ROOT)/.cache/go-build
export GOLANGCI_LINT_CACHE := $(ROOT)/.cache/golangci-lint
export BUILDX_CONFIG := $(ROOT)/.cache/buildx
FORMAT := $(ROOT)/tools/formatting/node_modules/.bin/prettier --config $(ROOT)/tools/formatting/prettier.json --plugin $(ROOT)/tools/formatting/node_modules/prettier-plugin-go-template/lib/index.js
TOOLS := $(ROOT)/.cache/tools
LAB := python3 $(ROOT)/scripts/labctl.py

.PHONY: setup up down destroy status inspect backup restore check build test smoke checkpoint rollback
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
check:
	@test -z "$$(gofmt -l cmd internal)" || (echo 'Run gofmt on Go files'; exit 1)
	@format_diff=$$($(TOOLS)/golangci-lint fmt --diff) || exit $$?; test -z "$$format_diff" || (echo "$$format_diff"; exit 1)
	$(FORMAT) --check "internal/web/assets/*"
	go mod tidy -diff
	go run ./scripts/check_go_doc_comments.go
	go vet ./...
	$(TOOLS)/golangci-lint run
	go test -race -shuffle=on ./...
	$(TOOLS)/gitleaks dir . --redact --no-banner
	python3 scripts/check_boundaries.py
	python3 scripts/check_quality_tier.py
smoke:
	python3 scripts/smoke.py
