"""01 の import graph を調べ、承認した依存方向を make check で確認する.

Go が報告する package ごとの import を allowlist と照合する。未分類の package や
逆依存があれば失敗する。ソースと DB は変更せず、関数内の呼出し方や意味までは評価しない。
"""

import json
import subprocess

# Go の import graph を使い、教材で定めた依存方向からの逸脱を検査する。
result = subprocess.run(
    ["go", "list", "-json", "./..."], capture_output=True, text=True, check=True
)
remaining = result.stdout.lstrip()
decoder = json.JSONDecoder()
prefix = "architecture-practice/01-monolith/"
allowed = {
    "cmd/library": {"internal/library", "internal/store", "internal/web"},
    "cmd/schema-docs": {"internal/store"},
    "scripts": set(),
    "internal/web": {"internal/library", "internal/store"},
    "internal/library": {"internal/store"},
    "internal/store": set(),
}
while remaining:
    package, end = decoder.raw_decode(remaining)
    package_name = package["ImportPath"].removeprefix(prefix)
    if package_name not in allowed:
        raise SystemExit(f"Unclassified package: {package_name}")
    for dependency in package.get("Imports", []):
        if dependency.startswith(prefix):
            target = dependency.removeprefix(prefix)
            if target not in allowed[package_name]:
                raise SystemExit(f"Forbidden dependency: {package_name} -> {target}")
        if package_name == "internal/store" and dependency == "net/http":
            raise SystemExit("Store must not import HTTP")
    remaining = remaining[end:].lstrip()
print(
    "PASS: cmd -> web -> library -> store; schema-docs -> store; no reverse application dependency"
)
