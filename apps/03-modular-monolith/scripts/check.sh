#!/bin/sh
# Rustの型/整形/警告とprivate宣言・境界を、実行結果として判定する。
set -eu
export RUFF_CACHE_DIR=/tmp/ruff-cache
cargo fmt --all --check
cargo check --workspace --all-targets --locked --offline
cargo clippy --workspace --all-targets --locked --offline -- -D warnings
sqlfluff lint --config /workspace/.sqlfluff crates/db/migrations docs/schema/ddl.sql
cargo nextest run --workspace --locked --offline
cargo test --doc --workspace --locked --offline
cargo build --workspace --locked --offline --message-format=json > .build/reports/artifacts.jsonl
python3 scripts/check_compiler_contracts.py
cargo run -p lab-codecheck --locked --offline -- .
python3 scripts/contracts.py
python3 -B -m unittest discover -s scripts -p 'test_*.py'
python3 scripts/schema_docs.py --check
ruff check scripts
ruff format --check scripts
gitleaks dir . --redact --no-banner
python3 -I /workspace/scripts/check_tier.py . --tier 1
cd /workspace
python3 -B scripts/check_plan.py
python3 -B scripts/check_quality_baseline.py
python3 -B scripts/check_python_docstrings.py .
python3 -B -m unittest discover -s scripts -p 'test_*.py'
ruff check .
ruff format --check .
