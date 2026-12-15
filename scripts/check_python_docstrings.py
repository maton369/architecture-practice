"""保守対象のPython moduleと名前付き宣言のGoogle形式docstringを検査する."""

import argparse
import ast
import os
import sys
from dataclasses import dataclass
from pathlib import Path

SKIPPED_DIRECTORIES = {
    ".build",
    ".cache",
    ".git",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "target",
    "vendor",
    "venv",
}


@dataclass(frozen=True)
class Finding:
    """docstring違反または構文errorのfile位置を表す."""

    path: str
    line: int
    name: str
    reason: str


def check_source(filename: str, source: str) -> list[Finding]:
    """Python sourceを解析し、moduleと全名前付き宣言のdocstring欠落を返す."""
    try:
        module = ast.parse(source, filename=filename)
    except SyntaxError as error:
        return [
            Finding(
                path=filename,
                line=error.lineno or 1,
                name="<syntax>",
                reason=error.msg,
            )
        ]

    findings: list[Finding] = []
    if ast.get_docstring(module) is None:
        findings.append(
            Finding(
                path=filename,
                line=1,
                name="<module>",
                reason="missing module docstring",
            )
        )

    def inspect_children(node: ast.AST, parent_name: str = "") -> None:
        """AST内のnested class/functionを含む全名前付き宣言を検査する."""
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                declaration_name = (
                    f"{parent_name}.{child.name}" if parent_name else child.name
                )
                if ast.get_docstring(child) is None:
                    findings.append(
                        Finding(
                            path=filename,
                            line=child.lineno,
                            name=declaration_name,
                            reason="missing declaration docstring",
                        )
                    )
                inspect_children(child, declaration_name)
            else:
                inspect_children(child, parent_name)

    inspect_children(module)
    return findings


def is_generated_source(source: str) -> bool:
    """先頭10行に標準的な生成ファイル標識があるかを判定する."""
    return any(
        line.lstrip().startswith("# Generated ") and "DO NOT EDIT" in line
        for line in source.splitlines()[:10]
    )


def check_tree(root: Path) -> list[Finding]:
    """root以下のfirst-party Python sourceを検査し相対pathを返す."""
    findings: list[Finding] = []
    for current, directories, filenames in os.walk(root):
        directories[:] = sorted(
            directory
            for directory in directories
            if directory not in SKIPPED_DIRECTORIES
        )
        for filename in sorted(filenames):
            if not filename.endswith(".py"):
                continue
            path = Path(current, filename)
            try:
                source = path.read_text(encoding="utf-8")
            except OSError as error:
                raise OSError(f"read Python source {path}: {error}") from error
            if is_generated_source(source):
                continue
            relative_path = path.relative_to(root).as_posix()
            findings.extend(check_source(relative_path, source))
    return sorted(
        findings, key=lambda finding: (finding.path, finding.line, finding.name)
    )


def main(argv: list[str] | None = None) -> int:
    """検査結果をfile/line付きで出力し、違反数に応じて終了codeを返す."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="repository root to inspect",
    )
    arguments = parser.parse_args(argv)
    try:
        findings = check_tree(arguments.root.resolve())
    except OSError as error:
        print(f"Python documentation check: {error}", file=sys.stderr)
        return 2

    for finding in findings:
        print(
            f"{finding.path}:{finding.line}: {finding.name}: {finding.reason}",
            file=sys.stderr,
        )
    if findings:
        return 1
    print("Python documentation check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
