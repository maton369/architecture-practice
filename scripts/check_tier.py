#!/usr/bin/env python3
"""quality-tier の静的に検査できる要件をリポジトリに対して確認する.

usage: check_tier.py [REPO] [--tier N]
  --tier 省略時は CLAUDE.md / .claude/CLAUDE.md の `quality-tier: N` を読む。
exit: 0 = 全件 OK, 1 = 未達あり, 2 = Tier 不明

同期元: maton369/claude-skills@6309fe3a984f7dee46fb8ba7604e67a80875521a
"""

import argparse
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

TIER_RE = re.compile(r"^\s*quality-tier:\s*([123])\b", re.M)
USES_RE = re.compile(r"^\s*-?\s*uses:\s*['\"]?([^\s'\"#]+)", re.M)
SHA_RE = re.compile(r"@[0-9a-f]{40}$")

# マニフェスト → いずれかが存在すべき lockfile
LOCKFILES = {
    "package.json": [
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "bun.lockb",
        "bun.lock",
    ],
    "pyproject.toml": ["uv.lock", "poetry.lock", "pdm.lock", "requirements.lock"],
    "Cargo.toml": ["Cargo.lock"],
    "go.mod": ["go.sum"],
    "Gemfile": ["Gemfile.lock"],
    "composer.json": ["composer.lock"],
}
SECRET_SCAN_FILES = [
    ".gitleaks.toml",
    ".secretlintrc",
    ".secretlintrc.json",
    ".secretlintrc.yml",
    ".trufflehog.yml",
    ".secrets.baseline",
]
SECRET_SCAN_WORDS = re.compile(r"gitleaks|secretlint|trufflehog|detect-secrets", re.I)


@dataclass
class Result:
    """品質要件ひとつの静的検査結果."""

    id: str
    tier: int
    ok: bool
    message: str


@dataclass
class Check:
    """Tierごとに実行する静的検査の定義."""

    id: str
    tier: int
    message: str
    fn: Callable[[Path], bool]


OVERRIDE_RE = re.compile(r"^\s*quality-tier-override:\s*(.+)$", re.M)


def read_tier(root: Path):
    """CLAUDE.mdから基準Tierとoverrideを読み取る.

    Args:
        root: 検査対象のrepository root。

    Returns:
        基準Tierとoverrideの最大値。metadataがない場合はNone。
    """
    for rel in ("CLAUDE.md", ".claude/CLAUDE.md"):
        p = root / rel
        if p.is_file():
            text = p.read_text(encoding="utf-8", errors="replace")
            m = TIER_RE.search(text)
            if m:
                override = OVERRIDE_RE.search(text)
                raised = (
                    [int(t) for t in re.findall(r"=\s*([123])\b", override.group(1))]
                    if override
                    else []
                )
                return max([int(m.group(1)), *raised])
    return None


def _read(p: Path) -> str:
    """UTF-8でfileを読み、存在しない設定は空文字列として扱う."""
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""


def _workflows(root: Path):
    """Workflow directoryからYAML設定を安定したfile名順に集める."""
    d = root / ".github" / "workflows"
    return sorted([*d.glob("*.yml"), *d.glob("*.yaml")]) if d.is_dir() else []


def _ci_text(root: Path) -> str:
    """CIとローカルhookの設定を結合し、検査toolの宣言確認に使う."""
    return "\n".join(
        _read(p)
        for p in [
            *_workflows(root),
            root / ".pre-commit-config.yaml",
            root / "lefthook.yml",
            root / "justfile",
            root / "Makefile",
        ]
    )


def has_lockfiles(root: Path) -> bool:
    """存在するmanifestごとに対応するlockfileがあるか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        すべてのmanifestにlockfileがある場合はTrue。
    """
    return all(
        any((root / lf).exists() for lf in locks)
        for manifest, locks in LOCKFILES.items()
        if (root / manifest).exists()
    )


def env_ignored(root: Path) -> bool:
    """`.gitignore`がenv fileを除外しているか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        env fileのignore ruleがある場合はTrue。
    """
    return any(
        re.match(r"^/?\.env(\*|\.\*)?$", line.strip())
        for line in _read(root / ".gitignore").splitlines()
    )


def has_secret_scan(root: Path) -> bool:
    """repositoryまたはCI設定にsecret scannerがあるか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        対応する設定またはCI commandがある場合はTrue。
    """
    return any((root / f).exists() for f in SECRET_SCAN_FILES) or bool(
        SECRET_SCAN_WORDS.search(_ci_text(root))
    )


# テスト・lint・型検査を実行していると読める語（IaC やリリースだけのワークフローは CI とみなさない）
CI_STEP_RE = re.compile(
    r"\b(test|tests|lint|typecheck|tsc|pytest|vitest|jest|rspec|mypy|ruff|eslint|biome|"
    r"go vet|cargo (?:test|clippy)|unittest)\b"
)


def has_ci(root: Path) -> bool:
    """repositoryにテストやlintを実行するCI設定があるか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        CIで検査を実行する設定がある場合はTrue。
    """
    runs_checks = any(
        CI_STEP_RE.search(re.sub(r"(^|\s)#.*$", "", _read(wf), flags=re.M))
        for wf in _workflows(root)
    )
    return runs_checks or any(
        (root / f).exists() for f in (".gitlab-ci.yml", ".circleci/config.yml")
    )


def has_dep_update(root: Path) -> bool:
    """DependabotまたはRenovateの設定があるか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        dependency update設定がある場合はTrue。
    """
    return any(
        (root / f).exists()
        for f in (
            ".github/dependabot.yml",
            ".github/dependabot.yaml",
            "renovate.json",
            "renovate.json5",
            ".github/renovate.json",
            ".renovaterc.json",
        )
    )


def actions_pinned(root: Path) -> bool:
    """workflow内の外部Action参照が40桁commit SHAで固定されているか調べる.

    Args:
        root: 検査対象のrepository root。

    Returns:
        すべての外部Action参照が固定されている場合はTrue。
    """
    for wf in _workflows(root):
        for ref in USES_RE.findall(_read(wf)):
            if ref.startswith(("./", "docker://")):
                continue
            if not SHA_RE.search(ref):
                return False
    return True


def actions_permissions(root: Path) -> bool:
    """すべてのworkflowにtop-level permissionsが明記されているか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        workflowがないか、すべてにpermissionsがある場合はTrue。
    """
    return all(re.search(r"^permissions:", _read(wf), re.M) for wf in _workflows(root))


ON_KEY_RE = re.compile(r"""^["']?on["']?\s*:\s*(.*)$""")


def workflow_events(text: str):
    """workflow最上位の`on:`に設定されたevent名を返す.

    PyYAMLを使わず、GitHub Actionsで使うスカラー、inline、block形式を扱う。

    Args:
        text: workflow YAML。

    Returns:
        最上位の`on:`に含まれるevent名の集合。
    """
    lines = [re.sub(r"(^|\s)#.*$", "", line).rstrip() for line in text.splitlines()]
    for i, line in enumerate(lines):
        match = ON_KEY_RE.match(line)
        if not match:
            continue
        if match.group(
            1
        ):  # on: push / on: [push, pull_request_target] / on: {pull_request_target: ...}
            return set(re.findall(r"[\w-]+", match.group(1)))
        block = []
        for child in lines[i + 1 :]:
            if child and not child[0].isspace():
                break
            if child.strip():
                block.append(child)
        if not block:
            return set()
        indent = min(len(c) - len(c.lstrip()) for c in block)
        names = set()
        for child in block:
            if len(child) - len(child.lstrip()) == indent:
                key = child.strip().lstrip("-").strip().split(":")[0]
                names.add(key.strip("\"' "))
        return names
    return set()


def no_pull_request_target(root: Path) -> bool:
    """workflowが危険な`pull_request_target` eventを使わないか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        eventを使うworkflowがない場合はTrue。
    """
    return not any(
        "pull_request_target" in workflow_events(_read(wf)) for wf in _workflows(root)
    )


TABLE_RE = re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?([\w.\"]+)", re.I)
RLS_RE = re.compile(
    r"alter\s+table\s+(?:only\s+)?(?:if\s+exists\s+)?([\w.\"]+)\s+enable\s+row\s+level\s+security",
    re.I,
)


def _table_name(raw: str) -> str:
    """SQL識別子の引用符とpublic schema修飾を除いて比較名へ正規化する."""
    name = raw.replace('"', "").lower()
    return name.split(".", 1)[1] if name.startswith("public.") else name


def supabase_rls(root: Path) -> bool:
    """Supabaseの各SQL tableでRLSが有効になっているか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        作成された全tableでRLSが有効な場合はTrue。
    """
    sql = (
        "\n".join(_read(p) for p in sorted((root / "supabase").glob("**/*.sql")))
        if (root / "supabase").is_dir()
        else ""
    )
    created = {_table_name(t) for t in TABLE_RE.findall(sql)}
    enabled = {_table_name(t) for t in RLS_RE.findall(sql)}
    return created <= enabled


MONEY = r"\w*(?:price|amount|total|fee|cost|balance|tax|money|subtotal|payment)\w*"
MONEY_FLOAT_SQL = re.compile(
    rf"\b{MONEY}\s+(?:float\d?|double(?:\s+precision)?|real)\b", re.I
)
MONEY_FLOAT_PRISMA = re.compile(rf"^\s*{MONEY}\s+Float\b", re.I | re.M)


def _schema_files(root: Path):
    """依存物とVCSを除き、SQLとPrismaのschema fileを列挙する."""
    return sorted(
        p
        for p in [*root.rglob("*.sql"), *root.rglob("*.prisma")]
        if p.is_file() and "node_modules" not in p.parts and ".git" not in p.parts
    )


def money_not_float(root: Path) -> bool:
    """SQL/Prisma schemaで金額列に浮動小数点型を使っていないか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        金額列に浮動小数点型が使われていない場合はTrue。
    """
    for p in _schema_files(root):
        pattern = MONEY_FLOAT_PRISMA if p.suffix == ".prisma" else MONEY_FLOAT_SQL
        if pattern.search(_read(p)):
            return False
    return True


def has_dep_cooldown(root: Path) -> bool:
    """依存の公開直後の版を避けるcooldown設定があるか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        対応するcooldown設定がある場合はTrue。
    """
    files = [
        "renovate.json",
        "renovate.json5",
        ".github/renovate.json",
        ".renovaterc.json",
        "pnpm-workspace.yaml",
        ".github/dependabot.yml",
        ".github/dependabot.yaml",
        ".npmrc",
        "bunfig.toml",
        "uv.toml",
        "pyproject.toml",
    ]
    text = "\n".join(_read(root / f) for f in files)
    return bool(
        re.search(
            r"minimumReleaseAge|minimum-release-age|min-release-age|exclude-newer|^\s*(?:-\s*)?cooldown:",
            text,
            re.M,
        )
    )


FROM_RE = re.compile(r"^\s*FROM\s+(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?", re.I | re.M)
USER_RE = re.compile(r"^\s*USER\s+(\S+)", re.I | re.M)


def _dockerfiles(root: Path):
    """依存物とVCSを除き、検査対象のDockerfileを列挙する."""
    return sorted(
        p
        for p in root.rglob("*Dockerfile*")
        if p.is_file() and "node_modules" not in p.parts and ".git" not in p.parts
    )


def dockerignore_secrets(root: Path) -> bool:
    """Dockerfileがある場合に`.dockerignore`がenv fileを除外するか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        Dockerfileがないか、env fileのignore ruleがある場合はTrue。
    """
    if not _dockerfiles(root):
        return True
    return any(
        re.match(r"^/?(\*\*/)?\.env(\*|\.\*)?$", line.strip())
        for line in _read(root / ".dockerignore").splitlines()
    )


def docker_nonroot(root: Path) -> bool:
    """各Dockerfileの最終stageがroot以外のuserを指定するか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        すべての最終stageに非root userがある場合はTrue。
    """
    for df in _dockerfiles(root):
        final_stage = re.split(r"^\s*FROM\s", _read(df), flags=re.I | re.M)[-1]
        users = USER_RE.findall(final_stage)
        if not users or users[-1].split(":")[0] in ("root", "0"):
            return False
    return True


def docker_digest(root: Path) -> bool:
    """Dockerfileの外部base imageがsha256 digestで固定されているか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        すべての外部base imageがdigest固定されている場合はTrue。
    """
    for df in _dockerfiles(root):
        text = _read(df)
        stages = {alias.lower() for _, alias in FROM_RE.findall(text) if alias}
        for image, _ in FROM_RE.findall(text):
            if image.lower() in stages or image == "scratch" or image.startswith("$"):
                continue
            if "@sha256:" not in image:
                return False
    return True


def _exists_any(*names: str) -> Callable[[Path], bool]:
    """指定したfileまたはdirectoryがひとつでも存在するか調べる関数を返す."""
    return lambda root: any((root / n).exists() for n in names)


def has_sbom(root: Path) -> bool:
    """CI設定にSBOM生成の記述があるか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        SBOM toolまたはformatへの言及がある場合はTrue。
    """
    return bool(re.search(r"sbom|syft|cyclonedx|spdx", _ci_text(root), re.I))


def has_adr(root: Path) -> bool:
    """ADRを保存するdirectoryに文書があるか確認する.

    Args:
        root: 検査対象のrepository root。

    Returns:
        対応するdirectoryに1件以上の文書がある場合はTrue。
    """
    return any(
        (root / d).is_dir() and any((root / d).iterdir())
        for d in ("docs/adr", "docs/decisions", "adr")
    )


CHECKS = [
    Check(
        "lockfile", 1, "マニフェストに対応する lockfile をコミットする", has_lockfiles
    ),
    Check("env-ignored", 1, ".gitignore で .env を除外する", env_ignored),
    Check(
        "secret-scan",
        1,
        "secret scan（gitleaks / secretlint 等）を pre-commit か CI に入れる",
        has_secret_scan,
    ),
    Check(
        "no-pr-target",
        1,
        "workflow で pull_request_target を使わない（tj-actions 型の secrets 窃取）",
        no_pull_request_target,
    ),
    Check(
        "supabase-rls",
        1,
        "supabase/ の全テーブルで ENABLE ROW LEVEL SECURITY する（anon キーで全件読める事故が最多）",
        supabase_rls,
    ),
    Check(
        "money-float",
        1,
        "金額の列を FLOAT/DOUBLE/REAL にしない（DECIMAL か最小通貨単位の整数）",
        money_not_float,
    ),
    Check(
        "dockerignore",
        1,
        "Dockerfile があるなら .dockerignore で .env を除外する",
        dockerignore_secrets,
    ),
    Check("ci", 2, "CI を用意する（lint・型・テストを必須化）", has_ci),
    Check(
        "docker-nonroot",
        2,
        "Dockerfile の最終ステージで非 root の USER を指定する",
        docker_nonroot,
    ),
    Check(
        "docker-digest",
        2,
        "Dockerfile の FROM を @sha256 ダイジェストで固定する（Dependabot docker で更新）",
        docker_digest,
    ),
    Check(
        "dep-update",
        2,
        "Dependabot / Renovate で依存の自動更新を設定する",
        has_dep_update,
    ),
    Check(
        "dep-cooldown",
        2,
        "新しい版を数日待ってから採用する（Renovate minimumReleaseAge / pnpm minimumReleaseAge / "
        "Dependabot cooldown / uv exclude-newer）",
        has_dep_cooldown,
    ),
    Check(
        "actions-pinned",
        2,
        "GitHub Actions の uses を 40 桁 SHA で固定する（pinact 等）",
        actions_pinned,
    ),
    Check(
        "actions-permissions",
        2,
        "各 workflow にトップレベル permissions を明記して最小化する",
        actions_permissions,
    ),
    Check(
        "readme",
        2,
        "README（セットアップ・構成）を置く",
        _exists_any("README.md", "README"),
    ),
    Check(
        "changelog",
        2,
        "CHANGELOG を置く（release-please 等で生成可）",
        _exists_any("CHANGELOG.md", "CHANGELOG"),
    ),
    Check(
        "security-md",
        3,
        "SECURITY.md（脆弱性報告窓口）を置く",
        _exists_any("SECURITY.md", ".github/SECURITY.md"),
    ),
    Check(
        "codeowners",
        3,
        "CODEOWNERS で必須レビュー者を定める",
        _exists_any("CODEOWNERS", ".github/CODEOWNERS", "docs/CODEOWNERS"),
    ),
    Check("sbom", 3, "CI で SBOM を生成する（syft / cyclonedx 等）", has_sbom),
    Check("adr", 3, "設計判断を ADR として docs/adr に残す", has_adr),
]


def run_checks(root: Path, tier: int):
    """指定Tierまでに該当する静的検査を実行する.

    Args:
        root: 検査対象のrepository root。
        tier: 実行する最大品質Tier。

    Returns:
        各検査の結果一覧。
    """
    return [
        Result(c.id, c.tier, c.fn(root), c.message) for c in CHECKS if c.tier <= tier
    ]


def main(argv=None) -> int:
    """CLI引数からTierを決め、静的検査結果と終了statusを出力する.

    Args:
        argv: parseするCLI引数。省略時はprocess引数を使う。

    Returns:
        全検査成功時は0、未達がある場合は1、Tier不明時は2。
    """
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--tier", type=int, choices=(1, 2, 3))
    args = ap.parse_args(argv)
    root = Path(args.repo)
    tier = args.tier or read_tier(root)
    if tier is None:
        print(
            "Tier 不明: --tier を指定するか CLAUDE.md に `quality-tier: N` を書く",
            file=sys.stderr,
        )
        return 2
    results = run_checks(root, tier)
    for r in results:
        print(f"{'OK ' if r.ok else 'NG '} [T{r.tier}] {r.id}: {r.message}")
    ng = sum(not r.ok for r in results)
    print(
        f"\nquality-tier {tier}: {len(results) - ng}/{len(results)} OK"
        "（静的検査のみ。ASVS 要件・テスト内容・運用は別途確認）"
    )
    return 1 if ng else 0


if __name__ == "__main__":
    sys.exit(main())
