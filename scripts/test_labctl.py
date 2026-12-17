"""launcherが複数の学習productを同時起動しないことを検証する."""

import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from subprocess import CalledProcessError, CompletedProcess
from unittest.mock import Mock, patch

import labctl
from labctl import (
    ensure_single_product,
    exclusive_lock,
    execute,
    remove_generated,
    run_tool,
    runtime_command,
)

CONTAINER_ID = "c" * 64
RUNNING_IMAGE = "sha256:" + "1" * 64


def checkpoint_results():
    """稼働containerの識別・image照合・health・tag成功の応答を返す."""
    return [
        CompletedProcess([], 0, CONTAINER_ID + "\n"),
        CompletedProcess([], 0, RUNNING_IMAGE + "\n"),
        CompletedProcess([], 0),
        CompletedProcess([], 0),
    ]


class LaunchControlTests(unittest.TestCase):
    """lifecycle controllerの単一product・lock・削除安全性を検証する."""

    def test_rust_smoke_checks_the_published_port_and_own_binary(self):
        """03もhost到達性の確認後に専用CLIの整合性smokeを呼ぶ."""
        with (
            patch("labctl.active_projects", return_value=["arch-03-modular-monolith"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.check_host_health") as health,
            patch("labctl.subprocess.run") as run,
        ):
            execute("smoke", "03-modular-monolith")
        health.assert_called_once_with("03-modular-monolith")
        self.assertIn("/commerce", run.call_args.args[0])
        self.assertEqual(run.call_args.args[0][-1], "smoke")

    def test_smoke_probes_host_before_container_business_checks(self):
        """container内だけ正常でもhostから到達しなければ成功にしない."""
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.check_host_health", create=True) as health,
            patch("labctl.subprocess.run") as run,
        ):
            execute("smoke", "02-layered")
        health.assert_called_once_with()
        self.assertIn("smoke", run.call_args.args[0])

    def test_host_failure_prevents_mutating_container_smoke(self):
        """公開portが到達不能ならCRUD用fixtureを追加する前に失敗する."""
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.check_host_health", create=True, side_effect=RuntimeError),
            patch("labctl.subprocess.run") as run,
            self.assertRaises(RuntimeError),
        ):
            execute("smoke", "02-layered")
        run.assert_not_called()

    def test_host_health_requires_small_valid_success_and_closes_connection(self):
        """固定localhostだけを接続先にし、不正応答・巨大応答・接続失敗を拒否する."""
        for status, body, failure in [
            (200, b'{"status":"ok"}', None),
            (503, b'{"status":"ok"}', None),
            (200, b"not-json", None),
            (200, b"x" * 1025, None),
            (200, b'{"status":"ok"}', OSError),
        ]:
            with self.subTest(status=status, size=len(body), failure=failure):
                connection = Mock()
                connection.getresponse.return_value.status = status
                connection.getresponse.return_value.read.return_value = body
                connection.request.side_effect = failure
                with patch(
                    "labctl.HTTPConnection", create=True, return_value=connection
                ) as factory:
                    if status == 200 and body == b'{"status":"ok"}' and failure is None:
                        labctl.check_host_health()
                    else:
                        with self.assertRaises(RuntimeError):
                            labctl.check_host_health()
                factory.assert_called_once_with("127.0.0.1", 18002, timeout=5)
                connection.close.assert_called_once_with()

    def test_other_product_blocks_start(self):
        """別productが稼働中なら起動を拒否する."""
        with self.assertRaises(RuntimeError):
            ensure_single_product("01-monolith", ["arch-02-layered"])

    def test_same_product_is_idempotent(self):
        """要求対象だけが稼働中なら同一product操作を許可する."""
        ensure_single_product("01-monolith", ["arch-01-monolith"])

    def test_same_product_tools_do_not_count_as_a_different_product(self):
        """一時的な検査containerも対応する教材として排他判定する."""
        ensure_single_product("02-layered", ["arch-02-layered-tools"])
        with self.assertRaises(RuntimeError):
            ensure_single_product("01-monolith", ["arch-02-layered-tools"])

    def test_runtime_entrypoints_are_explicit_for_each_implemented_product(self):
        """Goの実行fileをNode教材へ固定で流用しない."""
        self.assertEqual(runtime_command("01-monolith"), ["/library"])
        self.assertEqual(
            runtime_command("02-layered"), ["node", "/app/.build/cmd/directory.js"]
        )
        self.assertEqual(runtime_command("03-modular-monolith"), ["/commerce"])
        with self.assertRaises(RuntimeError):
            runtime_command("04-service-based")

    def test_node_checkpoint_checks_the_actual_node_http_health(self):
        """正常artifact保存前に02用の実行入口でhealthを確認する."""
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.subprocess.run", side_effect=checkpoint_results()) as run,
        ):
            execute("checkpoint", "02-layered")
        self.assertIn(
            [
                "docker",
                "exec",
                CONTAINER_ID,
                "node",
                "/app/.build/cmd/directory.js",
                "-mode",
                "health",
            ],
            [call.args[0] for call in run.call_args_list],
        )

    def test_checkpoint_tags_the_running_image_instead_of_mutable_latest(self):
        """latestが別imageへ移っていてもhealthを確認した実imageだけを保存する."""
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.subprocess.run", side_effect=checkpoint_results()) as run,
        ):
            execute("checkpoint", "02-layered")
        self.assertEqual(
            run.call_args.args[0],
            ["docker", "image", "tag", RUNNING_IMAGE, "arch-02-layered-app:baseline"],
        )

    def test_checkpoint_rejects_missing_or_ambiguous_containers(self):
        """同じserviceを1つに特定できない場合はcheckpointを作らない."""
        for output in ["", CONTAINER_ID + "\n" + "d" * 64]:
            with (
                self.subTest(output=output),
                patch("labctl.active_projects", return_value=["arch-02-layered"]),
                patch("labctl.exclusive_lock", return_value=nullcontext()),
                patch(
                    "labctl.subprocess.run",
                    return_value=CompletedProcess([], 0, output),
                ) as run,
                self.assertRaises(RuntimeError),
            ):
                execute("checkpoint", "02-layered")
            self.assertEqual(run.call_count, 1)

    def test_checkpoint_health_failure_preserves_existing_baseline(self):
        """実containerのhealthが失敗したら正常baselineを上書きしない."""
        responses = checkpoint_results()[:2] + [
            CalledProcessError(1, ["docker", "exec"])
        ]
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.subprocess.run", side_effect=responses) as run,
            self.assertRaises(CalledProcessError),
        ):
            execute("checkpoint", "02-layered")
        self.assertFalse(
            any(
                call.args[0][:3] == ["docker", "image", "tag"]
                for call in run.call_args_list
            )
        )

    def test_rollback_missing_baseline_does_not_stop_the_running_app(self):
        """baselineを用意できない場合は稼働appを停止する前に失敗する."""
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch(
                "labctl.subprocess.run",
                side_effect=CalledProcessError(1, ["docker", "image", "tag"]),
            ) as run,
            self.assertRaises(CalledProcessError),
        ):
            execute("rollback", "02-layered")
        self.assertEqual(run.call_args.args[0][:3], ["docker", "image", "tag"])

    def test_unavailable_running_image_never_falls_back_to_latest(self):
        """元imageを参照できない時は別latestへすり替えず失敗を返す."""
        responses = checkpoint_results()[:3] + [
            CalledProcessError(1, ["docker", "image", "tag"])
        ]
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.subprocess.run", side_effect=responses) as run,
            self.assertRaises(CalledProcessError),
        ):
            execute("checkpoint", "02-layered")
        self.assertEqual(
            run.call_args.args[0],
            ["docker", "image", "tag", RUNNING_IMAGE, "arch-02-layered-app:baseline"],
        )
        self.assertEqual(run.call_count, 4)

    def test_rollback_prepares_image_before_stopping_and_restarting(self):
        """復旧imageの準備が成功した後だけappの停止・再起動を行う."""
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.subprocess.run") as run,
        ):
            execute("rollback", "02-layered")
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual(
            commands[0],
            [
                "docker",
                "image",
                "tag",
                "arch-02-layered-app:baseline",
                "arch-02-layered-app:latest",
            ],
        )
        self.assertIn("down", commands[1])
        self.assertIn("up", commands[2])

    def test_tool_execution_is_a_container_command_and_blocks_other_products(self):
        """検査も同じ排他lock内でDockerへ渡し、hostでnpmを実行しない."""
        with (
            patch("labctl.active_projects", return_value=[]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.subprocess.run") as run,
        ):
            run_tool("02-layered", ["npm", "test"])
        command = run.call_args.args[0]
        self.assertEqual(command[:2], ["docker", "compose"])
        self.assertEqual(command[-3:], ["dev", "npm", "test"])
        with (
            patch("labctl.active_projects", return_value=["arch-01-monolith"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            self.assertRaises(RuntimeError),
        ):
            run_tool("02-layered", ["npm", "test"])

    def test_backup_refuses_a_running_node_product_before_any_subprocess(self):
        """稼働中のSQLiteをsnapshot操作する前に拒否する."""
        with (
            patch("labctl.active_projects", return_value=["arch-02-layered"]),
            patch("labctl.exclusive_lock", return_value=nullcontext()),
            patch("labctl.subprocess.run") as run,
            self.assertRaises(RuntimeError),
        ):
            execute("backup", "02-layered")
        run.assert_not_called()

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
