#!/bin/sh
# 実toolと実PGの結果をまとめ、設定の存在だけで合格にしない。
set -eu
uv lock --check --offline
ruff check src tests scripts
ruff format --check src tests scripts
mypy src tests scripts
python scripts/check_contracts.py
pytest --cov=workforce --cov-report=term --cov-report=xml:.build/reports/coverage.xml
python scripts/schema_docs.py --check
sqlfluff lint --config .sqlfluff migrations
gitleaks dir --redact --no-banner .
python -I /workspace/scripts/check_tier.py . --tier 1
cd /workspace
python -B scripts/check_plan.py
python -B scripts/check_quality_baseline.py
python -B scripts/check_python_docstrings.py .
python -B -m unittest discover -s scripts -p 'test_*.py'
ruff check .
ruff format --check .
