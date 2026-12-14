"""Verify that the launcher cannot start a second learning product."""

import tempfile
import unittest
from pathlib import Path

from labctl import ensure_single_product, exclusive_lock, remove_generated


class LaunchControlTests(unittest.TestCase):
    def test_other_product_blocks_start(self):
        with self.assertRaises(RuntimeError):
            ensure_single_product("01-monolith", ["arch-02-layered"])

    def test_same_product_is_idempotent(self):
        ensure_single_product("01-monolith", ["arch-01-monolith"])

    def test_lock_rejects_a_second_command(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "labs.lock"
            with (
                exclusive_lock(path),
                self.assertRaises(RuntimeError),
                exclusive_lock(path),
            ):
                self.fail("second command acquired the lock")

    def test_cleanup_never_follows_a_symlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = root / "app"
            app.mkdir()
            target = root / "unrelated"
            target.mkdir()
            (target / "keep.txt").write_text("keep")
            (app / ".build").symlink_to(target, target_is_directory=True)
            with self.assertRaises(RuntimeError):
                remove_generated(app)
            self.assertTrue((target / "keep.txt").exists())


if __name__ == "__main__":
    unittest.main()
