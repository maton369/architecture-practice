"""アプリのTier metadataを照合し、導入済みTier checkerへ委譲する."""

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
