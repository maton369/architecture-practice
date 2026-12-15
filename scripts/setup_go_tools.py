"""固定versionのGo検査binaryをchecksum検証後にrepository cacheへ導入する."""

import hashlib
import io
import platform
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = [
    ("gitleaks", "8.30.1", "gitleaks/gitleaks"),
    ("golangci-lint", "2.16.0", "golangci/golangci-lint"),
    ("tbls", "1.97.0", "k1LoW/tbls"),
]


def release_assets(name, version, system, architecture):
    """対応する公式release archiveとchecksum fileの名前を返す."""
    if name == "gitleaks":
        asset_architecture = "x64" if architecture == "amd64" else architecture
        return (
            f"gitleaks_{version}_{system}_{asset_architecture}.tar.gz",
            f"gitleaks_{version}_checksums.txt",
        )
    if name == "golangci-lint":
        return (
            f"golangci-lint-{version}-{system}-{architecture}.tar.gz",
            f"golangci-lint-{version}-checksums.txt",
        )
    if name == "tbls":
        archive_format = "zip" if system == "darwin" else "tar.gz"
        return (
            f"tbls_v{version}_{system}_{architecture}.{archive_format}",
            f"checksums-{system}.txt",
        )
    raise SystemExit(f"Unsupported check tool: {name}")


def binary_from_archive(name, archive_name, payload):
    """検証済みarchiveから指定binaryだけをmemory上で読み出す."""
    if archive_name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            member_name = next(
                (member for member in archive.namelist() if Path(member).name == name),
                None,
            )
            if member_name is None:
                raise SystemExit(f"Binary {name} was not found in {archive_name}")
            return archive.read(member_name)

    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        member = next(
            (
                item
                for item in archive.getmembers()
                if item.isfile() and Path(item.name).name == name
            ),
            None,
        )
        if member is None:
            raise SystemExit(f"Binary {name} was not found in {archive_name}")
        binary = archive.extractfile(member)
        if binary is None:
            raise SystemExit(f"Could not read binary {name} from {archive_name}")
        with binary:
            return binary.read()


def install_binary(path, payload):
    """検証済みpayloadを一時file経由で置換し、既存inodeを保つ."""
    # macOSで再install後に古い実行file参照が残るのを避けるため、完成した一時fileでinodeごと置き換える。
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
    """対応platformを確認し、checksum一致済みの検査toolをinstallする."""
    system = platform.system().lower()
    architecture = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "amd64"}.get(
        platform.machine()
    )
    if system not in ["darwin", "linux"] or architecture is None:
        raise SystemExit("Only macOS/Linux arm64/amd64 check tools are configured.")
    destination = ROOT / ".cache" / "tools"
    destination.mkdir(parents=True, exist_ok=True)
    for name, version, repository in TOOLS:
        archive, checksum_file = release_assets(name, version, system, architecture)
        base = f"https://github.com/{repository}/releases/download/v{version}/"
        with urllib.request.urlopen(base + checksum_file, timeout=60) as response:
            sums = response.read().decode()
        expected = next(
            (
                parts[0]
                for line in sums.splitlines()
                if len(parts := line.split()) == 2 and parts[-1].lstrip("*") == archive
            ),
            None,
        )
        if expected is None:
            raise SystemExit(f"Checksum for {archive} was not found in {checksum_file}")
        with urllib.request.urlopen(base + archive, timeout=60) as response:
            payload = response.read()
        if hashlib.sha256(payload).hexdigest() != expected:
            raise SystemExit(f"Checksum mismatch: {archive}")
        install_binary(
            destination / name,
            binary_from_archive(name, archive, payload),
        )
        print(f"Verified {name} {version}: {destination / name}")


if __name__ == "__main__":
    main()
