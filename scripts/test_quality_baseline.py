"""CIで使うTier 1補助検査が個人のSkillなしでも拒否側を検査することを確認する."""

import tempfile
import unittest
from pathlib import Path

from check_quality_baseline import check_baseline


class QualityBaselineTests(unittest.TestCase):
    """最小fixtureの合格とmetadata・依存・秘密対策の欠落を検査する."""

    def setUp(self):
        """外部通信やGit操作のない合成repositoryを各試験へ用意する."""
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.app = self.root / "apps/01-monolith"
        self.app.mkdir(parents=True)
        self.files = {
            "apps/01-monolith/CLAUDE.md": "quality-tier: 1\nstack: Go, SQLite\n",
            "apps/01-monolith/AGENTS.md": "quality-tier: 1\nstack: Go, SQLite\n",
            "apps/01-monolith/go.mod": "module example\n",
            "apps/01-monolith/go.sum": "checksum\n",
            "tools/formatting/package-lock.json": "{}\n",
            "apps/01-monolith/.gitignore": ".env\n.env.*\n",
            "apps/01-monolith/.dockerignore": ".env\n.env.*\n",
            "apps/01-monolith/Makefile": "check:\n\tgitleaks dir .\n",
        }
        for name, content in self.files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

    def test_accepts_repository_baseline_without_home_skills(self):
        """repository内の設定だけで補助検査を完了できることを確認する."""
        check_baseline(self.root)

    def test_rejects_missing_lock_or_env_exclusion(self):
        """依存checksumやignoreの欠落を成功として扱わないことを確認する."""
        for name in [
            "apps/01-monolith/go.sum",
            "tools/formatting/package-lock.json",
            "apps/01-monolith/.gitignore",
            "apps/01-monolith/.dockerignore",
        ]:
            with self.subTest(name=name):
                path = self.root / name
                path.unlink()
                with self.assertRaises(ValueError):
                    check_baseline(self.root)
                path.write_text(self.files[name])

    def test_rejects_mismatched_or_unsupported_tier(self):
        """metadata不一致と未対応Tierを暗黙にTier 1として検査しない."""
        for content in ["quality-tier: 2\nstack: Go, SQLite\n", "stack: Go, SQLite\n"]:
            with self.subTest(content=content):
                (self.app / "AGENTS.md").write_text(content)
                with self.assertRaises(ValueError):
                    check_baseline(self.root)

    def test_rejects_removed_scan_and_privileged_pr_trigger(self):
        """Secret scan欠落とpull_request_targetの持込みを拒否する."""
        (self.app / "Makefile").write_text("check:\n\ttrue\n")
        with self.assertRaises(ValueError):
            check_baseline(self.root)
        (self.app / "Makefile").write_text(self.files["apps/01-monolith/Makefile"])
        workflow = self.root / ".github/workflows/ci.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text("on:\n  pull_request_target:\n")
        with self.assertRaises(ValueError):
            check_baseline(self.root)

    def test_second_product_metadata_and_lock_are_checked_when_implemented(self):
        """02のmanifestがあれば01だけの検査で成功にしない."""
        app = self.root / "apps/02-layered"
        app.mkdir()
        (app / "package.json").write_text("{}")
        (app / "CLAUDE.md").write_text("quality-tier: 1\nstack: TypeScript, Docker\n")
        (app / "AGENTS.md").write_text("quality-tier: 2\nstack: TypeScript, Docker\n")
        with self.assertRaises(ValueError):
            check_baseline(self.root)
        (app / "AGENTS.md").write_text((app / "CLAUDE.md").read_text())
        with self.assertRaises(ValueError):
            check_baseline(self.root)
        for name, text in {
            ".gitignore": ".env\n.env.*\n",
            ".dockerignore": ".env\n.env.*\n",
            "package-lock.json": "{}",
            "Dockerfile": "FROM example",
            "Makefile": "check:\n\tdocker compose run dev",
            "scripts/check.sh": "gitleaks dir .\n",
        }.items():
            path = app / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        check_baseline(self.root)
        (app / "package-lock.json").unlink()
        with self.assertRaises(ValueError):
            check_baseline(self.root)

    def test_rust_checks_require_private_docs_and_compiler_commands(self):
        """Rustのmanifest存在だけでは合格せず、実検査呼出しの欠落を拒否する."""
        app = self.root / "apps/03-modular-monolith"
        files = {
            "CLAUDE.md": "quality-tier: 1\nstack: Rust, Docker\n",
            "AGENTS.md": "quality-tier: 1\nstack: Rust, Docker\n",
            "Cargo.toml": "[workspace]\n",
            "Cargo.lock": "lockfile\n",
            ".gitignore": ".env\n.env.*\n",
            ".dockerignore": ".env\n.env.*\n",
            "Dockerfile": "FROM example",
            "Makefile": "check:\n\tdocker compose run dev\n",
            "rust-toolchain.toml": "[toolchain]\nchannel='1.100.1'\n",
            "scripts/check.sh": "cargo check --workspace\ncargo clippy --workspace --all-targets -- -D warnings\ncargo run -p lab-codecheck\npython3 scripts/check_compiler_contracts.py\ngitleaks dir .\n",
        }
        for name, content in files.items():
            path = app / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        check_baseline(self.root)
        script = app / "scripts/check.sh"
        script.write_text(
            files["scripts/check.sh"].replace("cargo run -p lab-codecheck\n", "")
        )
        with self.assertRaises(ValueError):
            check_baseline(self.root)

    def test_python_product_requires_lock_and_actual_checks(self):
        """04のmanifestだけを合格にせず、lockと実検査commandの欠落を拒否する."""
        app = self.root / "apps/04-service-based"
        files = {
            "pyproject.toml": "[project]\nname='fixture'\n",
            "CLAUDE.md": "quality-tier: 1\nstack: Python, Docker\n",
            "AGENTS.md": "quality-tier: 1\nstack: Python, Docker\n",
            ".gitignore": ".env\n.env.*\n",
            ".dockerignore": ".env\n.env.*\n",
            "uv.lock": "lockfile\n",
            ".python-version": "3.14.11\n",
            "Dockerfile": "FROM example\n",
            "Makefile": "check:\n\tdocker compose run dev\n",
            "scripts/check.sh": "uv lock --check --offline\nruff check src tests scripts\nruff format --check src tests scripts\nmypy src tests scripts\npytest --cov=workforce\npython scripts/check_contracts.py\npython scripts/schema_docs.py --check\nsqlfluff lint migrations\ngitleaks dir .\n",
        }
        for name, content in files.items():
            path = app / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        check_baseline(self.root)
        (app / "uv.lock").unlink()
        with self.assertRaises(ValueError):
            check_baseline(self.root)
        (app / "uv.lock").write_text(files["uv.lock"])
        script = app / "scripts/check.sh"
        script.write_text(
            files["scripts/check.sh"].replace("mypy src tests scripts\n", "")
        )
        with self.assertRaises(ValueError):
            check_baseline(self.root)
