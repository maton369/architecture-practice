#!/bin/sh
# 型・規約・主要動作・ER・秘密・共通規約をDocker内で同じ順に検査する。
set -eu
npm run check
npm run build
node scripts/schema-docs.ts check
gitleaks dir . --redact --no-banner
python3 -I /workspace/scripts/check_tier.py . --tier 1
cd /workspace
python3 -B scripts/check_plan.py
python3 -B scripts/check_quality_baseline.py
python3 -B scripts/check_python_docstrings.py .
python3 -B -m unittest discover -s scripts -p 'test_*.py'
ruff check .
ruff format --check .
