"""launcherが複数の学習productを同時起動しないことを検証する."""

import tempfile
import unittest
from pathlib import Path

from labctl import ensure_single_product, exclusive_lock, remove_generated


class LaunchControlTests(unittest.TestCase):
    """lifecycle controllerの単一product・lock・削除安全性を検証する."""

    def test_other_product_blocks_start(self):
        """別productが稼働中なら起動を拒否する."""
        with self.assertRaises(RuntimeError):
            ensure_single_product("01-monolith", ["arch-02-layered"])

    def test_same_product_is_idempotent(self):
        """要求対象だけが稼働中なら同一product操作を許可する."""
        ensure_single_product("01-monolith", ["arch-01-monolith"])

    def test_lock_rejects_a_second_command(self):
        """同時実行中の別lifecycle commandがlockを取得できないことを確認する."""
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "labs.lock"
            with (
                exclusive_lock(path),
                self.assertRaises(RuntimeError),
                exclusive_lock(path),
            ):
                self.fail("second command acquired the lock")

    def test_cleanup_never_follows_a_symlink(self):
        """生成物削除がsymlinkの参照先へ波及しないことを確認する."""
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
