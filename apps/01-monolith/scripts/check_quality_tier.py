"""ユーザーのホームに依存せず、Tier 1の補助検査を実行する。"""

import os
import subprocess
from pathlib import Path


def metadata(path):
    """規約ファイルから品質Tierに関するmetadataを読み取る。

    Args:
        path: 読み取るCLAUDE.mdまたはAGENTS.md。

    Returns:
        品質Tierに関するキーと値の辞書。
    """
    return {
        key: value.strip()
        for line in path.read_text().splitlines()
        if ":" in line
        for key, value in [line.split(":", 1)]
        if key in {"quality-tier", "quality-tier-override", "stack"}
    }


if metadata(Path("CLAUDE.md")) != metadata(Path("AGENTS.md")):
    raise SystemExit("AGENTS.md and CLAUDE.md disagree on quality-tier/override/stack")


paths = [
    Path(__file__).resolve().parents[3] / "scripts/check_tier.py",
    Path.home() / ".agents/skills/quality-tier/scripts/check_tier.py",
    Path.home() / ".codex/skills/quality-tier/scripts/check_tier.py",
    Path.home() / ".claude/skills/quality-tier/scripts/check_tier.py",
]
if os.environ.get("QUALITY_TIER_CHECKER"):
    paths.insert(0, Path(os.environ["QUALITY_TIER_CHECKER"]))
checker = next((path for path in paths if path.is_file()), None)
if checker is None:
    raise SystemExit(
        "Set QUALITY_TIER_CHECKER to the installed quality-tier check_tier.py; verification remains incomplete."
    )
subprocess.run(["python3", "-I", str(checker), ".", "--tier", "1"], check=True)
