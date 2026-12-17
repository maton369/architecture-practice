"""01〜04のDDLと固定の非秘密行だけの秘密検査の許可範囲を検証する.

実migrationと生成ERを読み、既存教材の許可と新教材の追加を両立させる。
別pathや同じ行への追記まで除外しないことも確認する。
"""

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def reviewed_scan_rows():
    """確認済みDDLと不正UTF8の固定fixtureをpath・行番号付きで返す."""
    paths = [
        "apps/01-monolith/internal/store/migrations/0001_library.sql",
        "apps/02-layered/src/repository/migrations/0001_directory.sql",
        "apps/02-layered/docs/schema/erd.md",
        "apps/03-modular-monolith/crates/db/migrations/0001_commerce.sql",
        "apps/03-modular-monolith/docs/schema/ddl.sql",
        "apps/03-modular-monolith/crates/web/src/tests.rs",
        "apps/04-service-based/migrations/0001_workforce.sql",
        "apps/04-service-based/docs/schema/schema.json",
        "apps/04-service-based/src/workforce/cli.py",
    ]
    for path in paths:
        for number, line in enumerate((ROOT / path).read_text().splitlines(), 1):
            if (
                "PRIMARY K" + "EY" in line
                or (("/03-" in path or "/04-" in path) and "FOREIGN K" + "EY" in line)
                or (path.endswith("tests.rs") and "username=%FF" in line)
                or (
                    path.endswith("cli.py")
                    and line.strip() == "pass" + "word=pass" + "word,"
                )
            ):
                yield f"{path}:{number}:{line}"


def allowance_status(row):
    """git-secretsと同じPOSIX EREで、空行やcommentを除いた許可を評価する."""
    patterns = "\n".join(
        line
        for line in (ROOT / ".gitallowed").read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )
    result = subprocess.run(
        ["grep", "-Eq", patterns],
        input=row + "\n",
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError("Invalid secret-scan allowance expression")
    return result.returncode


class SecretAllowanceTests(unittest.TestCase):
    """既存DDLの誤検知防止と許可範囲の境界を守る."""

    def test_existing_and_new_product_ddl_remain_allowed(self):
        """04の追加で既存DDLの許可を失わず、確認済みの非秘密行だけを許可する."""
        rows = list(reviewed_scan_rows())
        self.assertEqual(len(rows), 44)
        for row in rows:
            with self.subTest(row=row):
                self.assertEqual(allowance_status(row), 0)

    def test_other_paths_and_appended_values_are_not_allowed(self):
        """同じDDLでも別pathや値の追記は秘密検査から除外しない."""
        for row in reviewed_scan_rows():
            with self.subTest(row=row):
                self.assertEqual(
                    allowance_status("elsewhere.sql:" + row.split(":", 1)[1]), 1
                )
                self.assertEqual(allowance_status(row + " AKIA" + "1" * 16), 1)
