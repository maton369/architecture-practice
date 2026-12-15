"""A reinstall must replace the executable instead of modifying its existing inode."""

import tempfile
import unittest
from pathlib import Path

import setup_go_tools


class InstallBinaryTests(unittest.TestCase):
    def test_reinstall_replaces_the_file_and_preserves_the_old_open_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tool"
            path.write_bytes(b"old binary")
            with path.open("rb") as previous:
                setup_go_tools.install_binary(path, b"verified replacement")
                self.assertEqual(previous.read(), b"old binary")
            self.assertEqual(path.read_bytes(), b"verified replacement")
            self.assertEqual(path.stat().st_mode & 0o777, 0o755)
            self.assertEqual(list(Path(directory).iterdir()), [path])


class ArchiveNameTests(unittest.TestCase):
    def test_gitleaks_uses_x64_asset_for_linux_amd64(self):
        self.assertEqual(
            setup_go_tools._archive_name("gitleaks", "8.30.1", "linux", "amd64"),
            "gitleaks_8.30.1_linux_x64.tar.gz",
        )

    def test_golangci_lint_uses_amd64_asset_for_linux(self):
        self.assertEqual(
            setup_go_tools._archive_name("golangci-lint", "2.16.0", "linux", "amd64"),
            "golangci-lint-2.16.0-linux-amd64.tar.gz",
        )
