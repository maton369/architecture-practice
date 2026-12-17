"""SQLの整形違反・構文不備・抑制指示を実SQLFluffで拒否する."""

import subprocess
import unittest
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[3] / ".sqlfluff"


def lint(sql):
    """DBへ接続せず、固定設定でstdinのSQLを検査する."""
    return subprocess.run(
        ["sqlfluff", "lint", "--config", str(CONFIG), "--format", "json", "-"],
        input=sql,
        text=True,
        capture_output=True,
        check=False,
    )


class SqlStyleTest(unittest.TestCase):
    """設定の存在だけでなく、可読性ルールとparse失敗の終了値を確認する."""

    def test_accepts_sqlite_dialect(self):
        """STRICTとPRAGMAを例外指定や方言の置換なしで受理する."""
        result = lint(
            "CREATE TABLE notes (\n"
            "    id INTEGER,\n"
            "    label TEXT\n"
            ") STRICT;\n\n"
            "PRAGMA user_version = 1;\n"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_layout_and_casing(self):
        """小文字keyword・詰めたカンマ・過長行を個別に拒否する."""
        cases = [
            ("keyword", "select 1;\n", "CP01"),
            ("comma", "SELECT coalesce(1,2);\n", "LT01"),
            ("length", "SELECT '" + "a" * 110 + "';\n", "LT05"),
        ]
        for label, sql, rule in cases:
            with self.subTest(label=label):
                result = lint(sql)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(rule, result.stdout)

    def test_rejects_parse_failure_and_noqa_bypass(self):
        """構文不備もinline抑制で隠した違反も成功にしない."""
        for sql, code in [
            ("CREATE TABLE notes (id INTEGER;\n", "PRS"),
            ("select 1; -- noqa: CP01\n", "CP01"),
        ]:
            with self.subTest(code=code):
                result = lint(sql)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(code, result.stdout)


if __name__ == "__main__":
    unittest.main()
