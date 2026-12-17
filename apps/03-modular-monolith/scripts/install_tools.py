"""固定版・固定SHA-256のLinux検査toolだけをDocker build内へ導入する."""

import hashlib
import io
import json
import platform
import tarfile
from pathlib import Path
from urllib.request import urlopen


def install_tools():
    """archive内の対象binary一つだけを取り出し、任意pathへの展開を許さない."""
    machine = {"aarch64": "arm64", "x86_64": "amd64"}[platform.machine()]
    manifest = json.loads(Path("tools.lock.json").read_text())
    for name, tool in manifest.items():
        artifact = tool["platforms"][machine]
        with urlopen(artifact["url"], timeout=120) as response:
            data = response.read(80 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != artifact["sha256"]:
            raise ValueError(f"Checksum mismatch: {name}")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
            members = [
                m
                for m in archive.getmembers()
                if m.isfile() and Path(m.name).name == name
            ]
            if len(members) != 1:
                raise ValueError(f"Expected one binary: {name}")
            source = archive.extractfile(members[0])
            if source is None:
                raise ValueError(f"Missing binary data: {name}")
            target = Path("/usr/local/bin") / name
            target.write_bytes(source.read())
            target.chmod(0o755)


if __name__ == "__main__":
    install_tools()
