"""Check the teaching dependency direction from Go's actual import graph."""

import json
import subprocess

result = subprocess.run(
    ["go", "list", "-json", "./..."], capture_output=True, text=True, check=True
)
remaining = result.stdout.lstrip()
decoder = json.JSONDecoder()
prefix = "architecture-practice/01-monolith/"
allowed = {
    "cmd/library": {"internal/library", "internal/store", "internal/web"},
    "internal/web": {"internal/library", "internal/store"},
    "internal/library": {"internal/store"},
    "internal/store": set(),
}
while remaining:
    package, end = decoder.raw_decode(remaining)
    package_name = package["ImportPath"].removeprefix(prefix)
    for dependency in package.get("Imports", []):
        if dependency.startswith(prefix):
            target = dependency.removeprefix(prefix)
            if target not in allowed[package_name]:
                raise SystemExit(f"Forbidden dependency: {package_name} -> {target}")
        if package_name == "internal/store" and dependency == "net/http":
            raise SystemExit("Store must not import HTTP")
    remaining = remaining[end:].lstrip()
print("PASS: cmd -> web -> library -> store; no reverse application dependency")
