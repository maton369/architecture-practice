"""教材の起動・検査・復旧を直列化し、同時稼働するproductを一つに制限する.

各appのMakefileから呼ばれ、slugに対応するCompose projectと専用資源だけを操作する。
他教材が稼働中なら自動停止せず拒否し、同じ教材の一時tool containerは同じ範囲として扱う。

DBのsnapshot操作はapp停止後に限定する。checkpointは稼働containerのhealthと実image IDを
結び付け、rollbackは復旧imageの準備後に再起動する。DBの巻戻しはrestoreと分ける。
通常の停止はデータを保持し、専用volumeと生成物の削除は明示的なdestroyだけで行う。
"""

import argparse
import fcntl
import json
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from service_lifecycle import execute as execute_services

ROOT = Path(__file__).resolve().parents[1]


def ensure_single_product(slug, active):
    """指定product以外に起動中のCompose projectがないことを確認する."""
    others = {project.removesuffix("-tools") for project in active} - {f"arch-{slug}"}
    if others:
        raise RuntimeError(
            f"Stop the current learning product first: {', '.join(sorted(others))}"
        )


@contextmanager
def exclusive_lock(path):
    """flockのadvisory lockを非blockingで取得し、協調するlauncher間の同時変更を拒否する."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(
                "Another learning-product command is running; wait and retry."
            ) from exc
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def remove_generated(app):
    """指定appの生成data/buildだけをsymlink拒否の上で削除する."""
    for name in [".data", ".build"]:
        directory = app / name
        if directory.is_symlink():
            raise RuntimeError(f"Refusing to remove a symlink: {directory}")
        if directory.exists():
            shutil.rmtree(directory)


def active_projects():
    """Docker daemonから稼働中のarchitecture-practice Compose projectを列挙する."""
    # 要求対象だけでなく、全Compose projectの稼働状態を調べる。
    result = subprocess.run(
        ["docker", "ps", "--format", '{{.Label "com.docker.compose.project"}}'],
        check=True,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return sorted(
        {line for line in result.stdout.splitlines() if line.startswith("arch-")}
    )


def runtime_command(slug):
    """実装済み教材のhealth/運用入口を返し、異なるruntimeへGoを流用しない."""
    commands = {
        "01-monolith": ["/library"],
        "02-layered": ["node", "/app/.build/cmd/directory.js"],
        "03-modular-monolith": ["/commerce"],
    }
    if slug not in commands:
        raise RuntimeError("No runtime command for this product")
    return commands[slug]


def check_host_health(slug="02-layered"):
    """実装済み02/03の公開localhostをhostから確認し、container内だけの成功を除外する.

    各教材固有の業務smokeを実行する前に呼ぶ。固定URLだけへ接続し、redirectや
    proxyを経由せず、5秒・1024byte以内の正常healthだけを受け付ける。
    応答本文や認証情報は例外へ含めない。
    """
    ports = {"02-layered": 18002, "03-modular-monolith": 18003}
    if slug not in ports:
        raise RuntimeError("No published health port for this product")
    port = ports[slug]
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        body = response.read(1025)
        if (
            response.status != 200
            or len(body) > 1024
            or json.loads(body) != {"status": "ok"}
        ):
            raise RuntimeError(
                f"{slug} localhost health failed; check published port {port}"
            )
    except (OSError, HTTPException, ValueError) as exc:
        raise RuntimeError(
            f"{slug} localhost health failed; check published port {port}"
        ) from exc
    finally:
        connection.close()


def save_checkpoint(compose, app, slug, baseline):
    """同一containerのhealth成功後に実image IDをbaselineへ保存する.

    executeが単一教材のlock内から呼ぶ。latestはbuildだけでも別imageへ動くため、
    稼働containerを1つに特定してから、そのcontainer自身を検査する。
    識別・healthの失敗では既存baselineを上書きせず、DBやappの稼働も変更しない。
    """
    selected = subprocess.run(
        [*compose, "ps", "-q", "app"],
        check=True,
        text=True,
        capture_output=True,
        cwd=app,
    ).stdout.split()
    if len(selected) != 1 or not re.fullmatch(r"[a-f0-9]{12,64}", selected[0]):
        raise RuntimeError("Checkpoint requires exactly one running app container")
    container_id = selected[0]
    image_id = subprocess.run(
        ["docker", "container", "inspect", "--format", "{{.Image}}", container_id],
        check=True,
        text=True,
        capture_output=True,
    ).stdout.strip()
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
        raise RuntimeError("Cannot identify the running app image")
    subprocess.run(
        ["docker", "exec", container_id, *runtime_command(slug), "-mode", "health"],
        check=True,
        cwd=app,
    )
    subprocess.run(["docker", "image", "tag", image_id, baseline], check=True)


def run_tool(slug, command):
    """開発検査も排他lock内のDockerで行い、hostへ依存を導入しない."""
    if not re.fullmatch(r"[0-9]{2}-[a-z0-9-]+", slug) or not command:
        raise RuntimeError("Invalid product or empty tool command")
    app = ROOT / "apps" / slug
    configuration = app / "compose.tools.yaml"
    if not configuration.is_file():
        raise RuntimeError("This product has no Docker development environment")
    with exclusive_lock(ROOT / ".runtime" / "labs.lock"):
        ensure_single_product(slug, active_projects())
        # subprocessのargv配列でcommandを渡し、shellによる展開/再解釈を行わない。
        subprocess.run(
            [
                "docker",
                "compose",
                "-p",
                f"arch-{slug}-tools",
                "-f",
                str(configuration),
                "run",
                "--rm",
                "dev",
                *command,
            ],
            check=True,
            cwd=app,
        )


def execute(action, slug):
    """承認済みlifecycle actionを単一product lock内で実行する."""
    if not re.fullmatch(r"[0-9]{2}-[a-z0-9-]+", slug):
        raise RuntimeError("Invalid learning-product slug")
    app = ROOT / "apps" / slug
    if not (app / "compose.yaml").is_file():
        raise RuntimeError(f"No implemented product: {slug}")
    compose = [
        "docker",
        "compose",
        "-p",
        f"arch-{slug}",
        "-f",
        str(app / "compose.yaml"),
    ]
    with exclusive_lock(ROOT / ".runtime" / "labs.lock"):
        active = active_projects()
        if action in [
            "up",
            "inspect",
            "backup",
            "restore",
            "rollback",
            "checkpoint",
            "guard",
            "smoke",
        ]:
            ensure_single_product(slug, active)
        if action == "guard":
            return
        if action in ["backup", "restore"] and f"arch-{slug}" in active:
            raise RuntimeError(
                "Run make down before backup/restore; data is preserved."
            )
        if slug == "04-service-based" and action in {
            "inspect",
            "smoke",
            "backup",
            "restore",
            "checkpoint",
            "rollback",
        }:
            execute_services(action, compose, app)
            return
        if action in ["checkpoint", "rollback"] and slug not in {
            "01-monolith",
            "02-layered",
            "03-modular-monolith",
        }:
            raise RuntimeError(
                "Image checkpoints cover only the implemented 01/02/03 single-app products"
            )
        image = f"arch-{slug}-app"
        if action == "checkpoint":
            if f"arch-{slug}" not in active:
                raise RuntimeError("Start and verify the app before checkpointing")
            save_checkpoint(compose, app, slug, image + ":baseline")
            return
        if action == "rollback":
            # 復旧imageの準備を先に済ませ、baseline欠落で稼働appまで止めない。
            subprocess.run(
                ["docker", "image", "tag", image + ":baseline", image + ":latest"],
                check=True,
            )
            subprocess.run([*compose, "down", "--remove-orphans"], check=True, cwd=app)
            subprocess.run(
                [*compose, "up", "-d", "--no-build", "--wait", "--wait-timeout", "60"],
                check=True,
                cwd=app,
            )
            return
        if action == "up":
            if f"arch-{slug}" in active:
                subprocess.run(
                    [*compose, "up", "-d", "--wait", "--wait-timeout", "60"],
                    check=True,
                    cwd=app,
                )
                return
            command = [
                *compose,
                "up",
                "-d",
                "--build",
                "--wait",
                "--wait-timeout",
                "60",
            ]
        elif action == "smoke":
            if slug not in {"02-layered", "03-modular-monolith"}:
                raise RuntimeError(
                    "Use the product-specific make smoke for this product"
                )
            if f"arch-{slug}" not in active:
                raise RuntimeError("Start the product before running its HTTP smoke")
            if slug == "02-layered":
                check_host_health()
            else:
                check_host_health(slug)
            command = [
                *compose,
                "exec",
                "-T",
                "app",
                *runtime_command(slug),
                "-mode",
                "smoke",
            ]
        elif action == "down":
            command = [*compose, "down", "--remove-orphans"]
        elif action == "destroy":
            command = [*compose, "down", "--volumes", "--remove-orphans"]
        elif action == "status":
            command = [*compose, "ps"]
        elif action in ["inspect", "backup", "restore", "rollback"]:
            if f"arch-{slug}" in active:
                command = [
                    *compose,
                    "exec",
                    "-T",
                    "app",
                    *runtime_command(slug),
                    "-mode",
                    action,
                ]
            else:
                command = [
                    *compose,
                    "run",
                    "--rm",
                    "--no-deps",
                    "-T",
                    "app",
                    "-mode",
                    action,
                ]
        else:
            raise RuntimeError("Unknown lifecycle action")
        subprocess.run(command, check=True, cwd=app)
        if action == "destroy":
            remove_generated(app)


def main():
    """CLI引数を検証してlifecycle actionを実行し、失敗statusを返す."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "up",
            "down",
            "destroy",
            "status",
            "inspect",
            "backup",
            "restore",
            "checkpoint",
            "rollback",
            "guard",
            "tool",
            "smoke",
        ],
    )
    parser.add_argument("slug")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        if args.action == "tool":
            command = args.command[1:] if args.command[:1] == ["--"] else args.command
            run_tool(args.slug, command)
        elif args.command:
            parser.error("Only tool accepts additional command arguments")
        else:
            execute(args.action, args.slug)
    except (RuntimeError, subprocess.SubprocessError) as exc:
        print(f"labctl: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
