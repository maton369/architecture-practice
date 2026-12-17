"""Cargoの許可依存と固定SQLの配置を検査する。意味上の認可は実DB試験で補う."""

from pathlib import Path

import tomllib

# 依存を追加する変更は境界の変更としてレビューする。無制限の例外を作らない。
ALLOWED = {
    "core": {"thiserror"},
    "db": {"lab-core", "rusqlite", "tempfile"},
    "identity": {
        "lab-core",
        "lab-db",
        "rusqlite",
        "argon2",
        "getrandom",
        "subtle",
        "tempfile",
    },
    "catalog": {"lab-core", "lab-identity", "rusqlite"},
    "inventory": {"lab-core", "lab-identity", "rusqlite"},
    "orders": {"lab-core", "lab-identity", "rusqlite"},
    "application": {
        "lab-core",
        "lab-db",
        "lab-identity",
        "lab-catalog",
        "lab-inventory",
        "lab-orders",
        "rusqlite",
        "tempfile",
    },
    "web": {
        "lab-core",
        "lab-db",
        "lab-identity",
        "lab-application",
        "axum",
        "tokio",
        "serde",
        "askama",
        "serde_urlencoded",
        "tower-http",
        "tower",
        "http-body-util",
        "rpassword",
        "tempfile",
    },
    "codecheck": {"syn"},
}


def check_dependencies(owner, dependencies):
    """Cargo aliasを実package名へ戻し、dev/build用を含む禁止依存を報告する."""
    problems = []
    for name, configuration in dependencies.items():
        actual = (
            configuration.get("package", name)
            if isinstance(configuration, dict)
            else name
        )
        if actual not in ALLOWED[owner]:
            problems.append(f"Forbidden dependency: {owner} -> {actual}")
    return problems


def check_workspace(root):
    """第一者crateのmanifestとSQL配置を検査し、生成物は探索しない."""
    problems = []
    for manifest in sorted((root / "crates").glob("*/Cargo.toml")):
        owner = manifest.parent.name
        if owner not in ALLOWED:
            problems.append(f"Unknown first-party crate: {owner}")
            continue
        data = tomllib.loads(manifest.read_text())
        if data.get("lints", {}).get("workspace") is not True:
            problems.append(f"Workspace lints not inherited: {owner}")
        for section in ["dependencies", "dev-dependencies", "build-dependencies"]:
            problems.extend(check_dependencies(owner, data.get(section, {})))
        for sql in manifest.parent.rglob("*.sql"):
            if owner != "db":
                problems.append(
                    f"SQL must remain fixed Rust literals in its owning module: {sql}"
                )
    return problems


def main():
    """検査違反を非zeroにし、設定の存在と意味上の保証を区別する."""
    problems = check_workspace(Path(__file__).resolve().parents[1])
    for problem in problems:
        print(problem)
    return bool(problems)


if __name__ == "__main__":
    raise SystemExit(main())
