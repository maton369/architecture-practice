"""Go検査toolの導入時にrelease選択・archive読み出し・再installの安全性を検証する."""

import io
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

import setup_go_tools


class LinuxReleaseAssetTests(unittest.TestCase):
    """Hosted runnerで必要なLinux asset名が公式releaseと一致することを確認する."""

    def test_gitleaks_amd64_uses_x64_release_asset(self):
        """Gitleaksのx86_64向けarchive名だけがx64表記になることを確認する."""
        archive, _ = setup_go_tools.release_assets(
            "gitleaks", "8.30.1", "linux", "amd64"
        )
        self.assertEqual(archive, "gitleaks_8.30.1_linux_x64.tar.gz")


class ReleaseAssetTests(unittest.TestCase):
    """OSとarchitectureに対応するrelease assetを選ぶ."""

    def test_tbls_macos_arm64_uses_zip_and_darwin_checksums(self):
        """Apple SiliconのmacOSでは署名対象のzip名とchecksum fileを選ぶ."""
        self.assertEqual(
            setup_go_tools.release_assets("tbls", "1.97.0", "darwin", "arm64"),
            ("tbls_v1.97.0_darwin_arm64.zip", "checksums-darwin.txt"),
        )

    def test_tbls_linux_amd64_uses_tarball_and_linux_checksums(self):
        """Linux amd64では公式tarball名とchecksum fileを選ぶ."""
        self.assertEqual(
            setup_go_tools.release_assets("tbls", "1.97.0", "linux", "amd64"),
            ("tbls_v1.97.0_linux_amd64.tar.gz", "checksums-linux.txt"),
        )


class ArchiveBinaryTests(unittest.TestCase):
    """release archiveからtool binaryだけを読み出す."""

    def test_reads_binary_from_zip_without_extracting_untrusted_paths(self):
        """zipの中身をfilesystemへ展開せず対象binaryを返す."""
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("../../tbls", b"verified binary")

        binary = setup_go_tools.binary_from_archive(
            "tbls", "tbls_v1.97.0_darwin_arm64.zip", payload.getvalue()
        )

        self.assertEqual(binary, b"verified binary")

    def test_reads_binary_from_tarball(self):
        """既存toolのtar.gzから対象binaryを返す."""
        payload = io.BytesIO()
        with tarfile.open(fileobj=payload, mode="w:gz") as archive:
            binary = tarfile.TarInfo("package/tool")
            binary.size = len(b"verified binary")
            archive.addfile(binary, io.BytesIO(b"verified binary"))

        self.assertEqual(
            setup_go_tools.binary_from_archive(
                "tool", "tool.tar.gz", payload.getvalue()
            ),
            b"verified binary",
        )

    def test_missing_binary_returns_an_actionable_error(self):
        """対象binaryがarchiveになければ不足fileを示して失敗する."""
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("not-the-tool", b"other binary")

        with self.assertRaisesRegex(SystemExit, "tbls"):
            setup_go_tools.binary_from_archive(
                "tbls", "tbls_v1.97.0_darwin_arm64.zip", payload.getvalue()
            )


class InstallBinaryTests(unittest.TestCase):
    """binaryのatomic replacementが既存fileの利用を妨げないことを検証する."""

    def test_reinstall_replaces_the_file_and_preserves_the_old_open_copy(self):
        """再install後もopen済みinodeと実行permissionが維持される."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tool"
            path.write_bytes(b"old binary")
            with path.open("rb") as previous:
                setup_go_tools.install_binary(path, b"verified replacement")
                self.assertEqual(previous.read(), b"old binary")
            self.assertEqual(path.read_bytes(), b"verified replacement")
            self.assertEqual(path.stat().st_mode & 0o777, 0o755)
            self.assertEqual(list(Path(directory).iterdir()), [path])
