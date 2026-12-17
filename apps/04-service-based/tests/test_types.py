"""実mypyへ型違反を渡し、設定の存在だけで型安全性を判定しない."""

import subprocess
import sys
from pathlib import Path


def test_mypy_rejects_wrong_return_type(tmp_path: Path) -> None:
    """戻り値が宣言型と異なるfixtureを実checkerが拒否することを確認する."""
    path = tmp_path / "invalid_return.py"
    path.write_text('def answer() -> int:\n    return "wrong-type"\n')
    result = subprocess.run(
        [sys.executable, "-m", "mypy", "--strict", "--no-incremental", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1 and "return-value" in result.stdout
