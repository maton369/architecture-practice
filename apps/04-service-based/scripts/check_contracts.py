"""runtimeの相互import・動的SQL・書込所有権をASTで検査する.

実行するqueryの構文だけを扱う。文字列内の説明や関数名の部分一致を認可保証にせず、
値バインド・tenant・lock・Txの意味は実PG/HTTPの試験で補う。
"""

import ast
import re
import sys
from pathlib import Path


def inspect_source(source: str, path: str) -> list[str]:
    """第一者sourceを解析し、固定query以外とservice境界の違反を返す."""
    tree = ast.parse(source)
    problems: list[str] = []
    owner = path.split("/")[0]
    for node in ast.walk(tree):
        if isinstance(node, (ast.ImportFrom, ast.Import)):
            modules = [alias.name for alias in node.names]
            if isinstance(node, ast.ImportFrom):
                modules.append(node.module or "")
            if owner in {"hr", "attendance", "common"}:
                forbidden = {"hr", "attendance"} - {owner}
                if any(
                    part in imported.split(".")
                    for imported in modules
                    for part in forbidden
                ):
                    problems.append(f"{path}:{node.lineno}: forbidden import")
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in {"execute", "executemany"} or not node.args:
            continue
        query = node.args[0]
        # 固定migration pathから読んだ内容だけを扱う、初期化専用の例外。
        if (
            path == "common/db.py"
            and isinstance(query, ast.Name)
            and query.id == "content"
        ):
            continue
        if not isinstance(query, ast.Constant) or not isinstance(query.value, str):
            problems.append(f"{path}:{node.lineno}: dynamic SQL")
            continue
        sql = query.value
        if re.search(r"\bSELECT\s+\*", sql, flags=re.I):
            problems.append(f"{path}:{node.lineno}: explicit columns required")
        if owner not in {"hr", "attendance"}:
            continue
        expected = "employees" if owner == "hr" else "attendance"
        for match in re.finditer(
            r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+([a-z_]+)", sql, re.I
        ):
            if match[1].lower() != expected:
                problems.append(f"{path}:{node.lineno}: SQL ownership violation")
    return problems


def main() -> int:
    """全runtime moduleを探索し、検査で拒否したsourceを成功として扱わない."""
    root = Path(__file__).resolve().parents[1] / "src/workforce"
    problems = [
        problem
        for path in sorted(root.rglob("*.py"))
        for problem in inspect_source(path.read_text(), str(path.relative_to(root)))
    ]
    for problem in problems:
        sys.stderr.write(problem + "\n")
    return bool(problems)


if __name__ == "__main__":
    raise SystemExit(main())
