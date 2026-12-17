"""個人のSkill導入に依存しない実装済み01〜04のTier 1設定補助検査を実行する."""

import re
from pathlib import Path


def metadata(path):
    """Instruction fileからTier・override・stackの宣言を抽出する."""
    return {
        key: value.strip()
        for line in path.read_text().splitlines()
        if ":" in line
        for key, value in [line.split(":", 1)]
        if key in {"quality-tier", "quality-tier-override", "stack"}
    }


def required_text(path):
    """必須の通常fileを読み、欠落・空fileを検査errorにする."""
    if not path.is_file() or not (content := path.read_text()).strip():
        raise ValueError(f"Missing or empty baseline file: {path}")
    return content


def check_metadata(app):
    """実装済みappの二つのinstructionと明示Tierを照合する."""
    declared = metadata(app / "CLAUDE.md")
    if declared != metadata(app / "AGENTS.md"):
        raise ValueError(
            "AGENTS.md and CLAUDE.md disagree on quality-tier/override/stack"
        )
    if (
        declared.get("quality-tier") != "1"
        or not declared.get("stack")
        or declared.get("quality-tier-override")
    ):
        raise ValueError("This baseline covers explicit Tier 1 without overrides only")


def check_environment_exclusions(app):
    """VCSとDockerの双方でenv除外が欠落していないことを確かめる."""
    for name in [".gitignore", ".dockerignore"]:
        patterns = set(required_text(app / name).splitlines())
        if not {".env", ".env.*"}.issubset(patterns):
            raise ValueError(f"{name} must exclude .env and .env.*")


def check_rust_baseline(root):
    """03の型・警告・private説明・実compiler検査を呼ぶ設定が欠落していないか確認する."""
    app = root / "apps/03-modular-monolith"
    if not (app / "Cargo.toml").is_file():
        return
    check_metadata(app)
    check_environment_exclusions(app)
    for name in ["Cargo.lock", "rust-toolchain.toml", "Dockerfile", "Makefile"]:
        required_text(app / name)
    checks = [
        line.strip()
        for line in required_text(app / "scripts/check.sh").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    for command in [
        "cargo check --workspace",
        "cargo clippy --workspace --all-targets",
        "cargo run -p lab-codecheck",
        "python3 scripts/check_compiler_contracts.py",
        "gitleaks dir",
    ]:
        if not any(line.startswith(command) for line in checks):
            raise ValueError(f"03 checks must invoke {command}")
    if not any(
        line.startswith("cargo clippy ") and "-D warnings" in line for line in checks
    ):
        raise ValueError("03 Clippy must reject warnings")


def check_python_baseline(root):
    """04のlockと実checker呼出しを確認し、設定の存在だけを合格にしない."""
    app = root / "apps/04-service-based"
    if not (app / "pyproject.toml").is_file():
        return
    check_metadata(app)
    check_environment_exclusions(app)
    for name in ["uv.lock", ".python-version", "Dockerfile", "Makefile"]:
        required_text(app / name)
    checks = required_text(app / "scripts/check.sh").splitlines()
    for command in [
        "uv lock --check",
        "ruff check",
        "ruff format --check",
        "mypy ",
        "pytest --cov=workforce",
        "python scripts/check_contracts.py",
        "python scripts/schema_docs.py --check",
        "sqlfluff lint",
        "gitleaks dir",
    ]:
        if not any(line.startswith(command) for line in checks):
            raise ValueError(f"04 checks must invoke {command}")


def check_baseline(root):
    """実装済みappのmetadata・依存固定file・秘密対策設定を検査する.

    設定の存在を確認する補助検査であり、scan実行・Git commit・ASVSや
    コメントの意味品質を保証しない。実行検査はmake checkの別工程で行う。
    """
    app = root / "apps/01-monolith"
    check_metadata(app)
    for path in [
        app / "go.mod",
        app / "go.sum",
        root / "tools/formatting/package-lock.json",
    ]:
        required_text(path)
    check_environment_exclusions(app)
    if not re.search(r"^\t.*gitleaks\s+dir\b", required_text(app / "Makefile"), re.M):
        raise ValueError("Makefile must include the local gitleaks scan")
    second = root / "apps/02-layered"
    if (second / "package.json").is_file():
        check_metadata(second)
        check_environment_exclusions(second)
        for name in ["package-lock.json", "Dockerfile", "Makefile", "scripts/check.sh"]:
            required_text(second / name)
        if not re.search(
            r"^gitleaks\s+dir\b", required_text(second / "scripts/check.sh"), re.M
        ):
            raise ValueError("02 checks must include the local gitleaks scan")
    check_rust_baseline(root)
    check_python_baseline(root)
    for workflow in (root / ".github/workflows").glob("*.y*ml"):
        if re.search(r"^\s*pull_request_target\s*:", workflow.read_text(), re.M):
            raise ValueError(
                f"Privileged pull_request_target is outside this CI contract: {workflow}"
            )


def main():
    """補助検査を実行し、未達は非zero終了で報告する."""
    try:
        check_baseline(Path(__file__).resolve().parents[1])
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
    print("PASS: repository Tier 1 configuration baseline (static checks only)")


if __name__ == "__main__":
    main()
