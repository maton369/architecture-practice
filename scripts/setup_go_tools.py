"""Download only pinned Go check binaries into the repository cache, verifying release checksums."""

import hashlib
import io
import platform
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = [
    ("gitleaks", "8.30.1", "gitleaks/gitleaks"),
    ("golangci-lint", "2.16.0", "golangci/golangci-lint"),
]


def install_binary(path, payload):
    # Replacing the inode also avoids stale executable mappings after a reinstall
    # on macOS; the existing tool remains intact until the new file is complete.
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=f".{path.name}-", delete=False
    ) as temporary:
        pending = Path(temporary.name)
        try:
            temporary.write(payload)
            temporary.close()
            pending.chmod(0o755)
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def main():
    system = platform.system().lower()
    architecture = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "amd64"}.get(
        platform.machine()
    )
    if system not in ["darwin", "linux"] or architecture is None:
        raise SystemExit("Only macOS/Linux arm64/amd64 check tools are configured.")
    destination = ROOT / ".cache" / "tools"
    destination.mkdir(parents=True, exist_ok=True)
    for name, version, repository in TOOLS:
        if name == "gitleaks":
            archive = f"gitleaks_{version}_{system}_{architecture}.tar.gz"
            checksum_file = f"gitleaks_{version}_checksums.txt"
        else:
            archive = f"golangci-lint-{version}-{system}-{architecture}.tar.gz"
            checksum_file = f"golangci-lint-{version}-checksums.txt"
        base = f"https://github.com/{repository}/releases/download/v{version}/"
        with urllib.request.urlopen(base + checksum_file, timeout=60) as response:
            sums = response.read().decode()
        expected = next(
            line.split()[0]
            for line in sums.splitlines()
            if line.split()[-1].lstrip("*") == archive
        )
        with urllib.request.urlopen(base + archive, timeout=60) as response:
            payload = response.read()
        if hashlib.sha256(payload).hexdigest() != expected:
            raise SystemExit(f"Checksum mismatch: {archive}")
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as bundle:
            member = next(
                item
                for item in bundle.getmembers()
                if item.isfile() and Path(item.name).name == name
            )
            with bundle.extractfile(member) as binary:
                install_binary(destination / name, binary.read())
        print(f"Verified {name} {version}: {destination / name}")


if __name__ == "__main__":
    main()
