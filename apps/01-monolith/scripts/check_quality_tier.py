"""01 の Tier metadata と静的な品質設定を make check から照合する.

まず repository baseline を実行し、同梱または導入済みの checker に検査を委ねる。
ローカルの Skill がない環境でも共通 baseline を省かない。判定は設定の確認であり、
業務動作・認可・本人の理解を確認したという総合 Tier 完了宣言には使わない。
"""

import os
import runpy
import subprocess
from pathlib import Path

# CIでも同じrepository内の検査を必ず行い、個人のSkillは追加検査として扱う。
root = Path(__file__).resolve().parents[3]
runpy.run_path(str(root / "scripts/check_quality_baseline.py"), run_name="__main__")
paths = [
    root / "scripts/check_tier.py",
    Path.home() / ".agents/skills/quality-tier/scripts/check_tier.py",
    Path.home() / ".codex/skills/quality-tier/scripts/check_tier.py",
    Path.home() / ".claude/skills/quality-tier/scripts/check_tier.py",
]
if os.environ.get("QUALITY_TIER_CHECKER"):
    configured = Path(os.environ["QUALITY_TIER_CHECKER"])
    if not configured.is_file():
        raise SystemExit("QUALITY_TIER_CHECKER does not identify an installed checker")
    paths.insert(0, configured)
checker = next((path for path in paths if path.is_file()), None)
if checker is None:
    print(
        "External quality-tier Skill is not installed; repository baseline only. Overall Tier completion is not asserted."
    )
else:
    subprocess.run(["python3", "-I", str(checker), ".", "--tier", "1"], check=True)
