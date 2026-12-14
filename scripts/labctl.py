"""Composeのライフサイクル操作を一度に一教材だけへ直列化する。"""

import argparse
import fcntl
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def ensure_single_product(slug, active):
    """指定教材以外に稼働中の教材がないことを確認する。

    Args:
        slug: 操作対象の教材slug。
        active: 現在稼働しているCompose project名の一覧。

    Raises:
        RuntimeError: 別の教材が稼働している場合。
    """
    others = set(active) - {f"arch-{slug}"}
    if others:
        raise RuntimeError(
            f"Stop the current learning product first: {', '.join(sorted(others))}"
        )


@contextmanager
def exclusive_lock(path):
    """指定ファイルの排他lockをcontextの終了まで保持する。

    Args:
        path: lock fileの保存先。

    Yields:
        排他lockを保持している間、呼び出し側へ制御を渡す。

    Raises:
        RuntimeError: 別の教材操作がすでにlockを保持している場合。
    """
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
    """教材directory内の生成済みdataとbuild成果物を削除する。

    Args:
        app: 削除対象の教材directory。

    Raises:
        RuntimeError: 削除対象がsymlinkの場合。
    """
    for name in [".data", ".build"]:
        directory = app / name
        if directory.is_symlink():
            raise RuntimeError(f"Refusing to remove a symlink: {directory}")
        if directory.exists():
            shutil.rmtree(directory)


def active_projects():
    """稼働中のCompose projectから教材用projectだけを返す。

    Returns:
        `arch-`で始まる稼働中project名のsort済み一覧。
    """
    # Inspect every Compose project, not just the requested product.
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


def execute(action, slug):
    """教材の検証済みCompose lifecycle操作を実行する。

    Args:
        action: 実行するlifecycle操作。
        slug: 対象の教材slug。

    Raises:
        RuntimeError: 教材、稼働状態、操作の組み合わせが許可されない場合。
        subprocess.SubprocessError: Docker commandが失敗した場合。
    """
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
        if action in ["up", "inspect", "backup", "restore", "rollback"]:
            ensure_single_product(slug, active)
        if action in ["backup", "restore"] and f"arch-{slug}" in active:
            raise RuntimeError(
                "Run make down before backup/restore; data is preserved."
            )
        if action in ["checkpoint", "rollback"] and slug != "01-monolith":
            raise RuntimeError(
                "Image checkpoints currently cover only the implemented single-app monolith"
            )
        image = f"arch-{slug}-app"
        if action == "checkpoint":
            if f"arch-{slug}" not in active:
                raise RuntimeError("Start and verify the app before checkpointing")
            subprocess.run(
                [*compose, "exec", "-T", "app", "/library", "-mode", "health"],
                check=True,
                cwd=app,
            )
            subprocess.run(
                ["docker", "image", "tag", image + ":latest", image + ":baseline"],
                check=True,
            )
            return
        if action == "rollback":
            subprocess.run([*compose, "down", "--remove-orphans"], check=True, cwd=app)
            subprocess.run(
                ["docker", "image", "tag", image + ":baseline", image + ":latest"],
                check=True,
            )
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
        elif action == "down":
            command = [*compose, "down", "--remove-orphans"]
        elif action == "destroy":
            command = [*compose, "down", "--volumes", "--remove-orphans"]
        elif action == "status":
            command = [*compose, "ps"]
        elif action in ["inspect", "backup", "restore", "rollback"]:
            if f"arch-{slug}" in active:
                command = [*compose, "exec", "-T", "app", "/library", "-mode", action]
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
    """CLI引数を検証し、教材操作の終了statusを返す。

    Returns:
        成功時は0、操作失敗時は1。
    """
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
        ],
    )
    parser.add_argument("slug")
    args = parser.parse_args()
    try:
        execute(args.action, args.slug)
    except (RuntimeError, subprocess.SubprocessError) as exc:
        print(f"labctl: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
