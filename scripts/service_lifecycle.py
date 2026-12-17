"""04の複数imageと共有PostgreSQLを、labctlの単一product lock内で扱う.

旧教材の単一app向けsnapshotは流用せず、4つの実image IDとDB契約・Caddy設定を保存する。
DB backup/restoreはapp停止後だけに限定し、restore候補を一時DBで検証してから反映する。
"""

import hashlib
import json
import re
import secrets
import subprocess
from http.client import HTTPConnection

SERVICES = ("hr", "attendance", "edge", "db")


def validate_baseline(data):
    """不足したimageや外部参照を、停止/再起動等の副作用の前に拒否する."""
    if not isinstance(data, dict) or set(data) != {
        "images",
        "db_digest",
        "config_digest",
    }:
        raise RuntimeError("Invalid service baseline")
    if not isinstance(data["images"], dict) or set(data["images"]) != set(SERVICES):
        raise RuntimeError("Baseline must contain all four runtime images")
    for image in data["images"].values():
        if not isinstance(image, str) or not re.fullmatch(
            r"sha256:[0-9a-f]{64}", image
        ):
            raise RuntimeError("Baseline requires a local immutable image ID")
    for name in ("db_digest", "config_digest"):
        if not isinstance(data[name], str) or not re.fullmatch(
            r"[0-9a-f]{64}", data[name]
        ):
            raise RuntimeError("Invalid baseline digest")


def run(command, app, *, data=None):
    """shellを使わずcommand配列を実行し、DB本文/認証値を失敗表示へ含めない."""
    result = subprocess.run(
        command, cwd=app, input=data, capture_output=True, check=False
    )
    if result.returncode:
        raise RuntimeError(
            "Service lifecycle command failed; inspect the service state"
        )
    return result.stdout


def db_digest(compose, app, database="workforce"):
    """共有DBの対応migrationだけを確認し、hashやsessionを取得しない."""
    value = (
        run(
            [
                *compose,
                "exec",
                "-T",
                "db",
                "psql",
                "-U",
                "postgres",
                "-d",
                database,
                "-At",
                "-c",
                "SELECT digest FROM schema_migrations WHERE version = 1",
            ],
            app,
        )
        .decode()
        .strip()
    )
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise RuntimeError("Unsupported database migration")
    return value


def build_directory(app):
    """生成専用directory以外へbackupや設定を出力せず、symlinkを拒否する."""
    directory = app / ".build"
    if directory.is_symlink():
        raise RuntimeError("Refusing symlink")
    directory.mkdir(exist_ok=True)
    for name in (
        "baseline.json",
        "Caddyfile.baseline",
        "rollback.compose.json",
        "workforce.dump",
    ):
        if (directory / name).is_symlink():
            raise RuntimeError("Refusing symlink")
    return directory


def checkpoint(compose, app):
    """全serviceのhealthyと実image IDを対応させ、設定/DB契約と一緒に保存する."""
    images = {}
    for service in SERVICES:
        container = run([*compose, "ps", "-q", service], app).decode().strip()
        if not re.fullmatch(r"[0-9a-f]{12,64}", container):
            raise RuntimeError("All services must be running")
        record = json.loads(run(["docker", "inspect", container], app))[0]
        if record["State"].get("Health", {}).get("Status") != "healthy":
            raise RuntimeError("All services must be healthy")
        images[service] = record["Image"]
    config = (app / "Caddyfile").read_bytes()
    baseline = {
        "images": images,
        "db_digest": db_digest(compose, app),
        "config_digest": hashlib.sha256(config).hexdigest(),
    }
    validate_baseline(baseline)
    directory = build_directory(app)
    (directory / "Caddyfile.baseline").write_bytes(config)
    (directory / "baseline.json").write_text(json.dumps(baseline, indent=2) + "\n")


def rollback(compose, app):
    """DB契約と全imageの存在を確かめてから、保存設定とimageで再起動する."""
    directory = build_directory(app)
    baseline = json.loads((directory / "baseline.json").read_text())
    validate_baseline(baseline)
    configuration = directory / "Caddyfile.baseline"
    if (
        hashlib.sha256(configuration.read_bytes()).hexdigest()
        != baseline["config_digest"]
    ):
        raise RuntimeError("Baseline configuration changed")
    for image in baseline["images"].values():
        run(["docker", "image", "inspect", image], app)
    if db_digest(compose, app) != baseline["db_digest"]:
        raise RuntimeError("Restore a compatible database before image rollback")
    services = {name: {"image": image} for name, image in baseline["images"].items()}
    services["bootstrap"] = {"image": baseline["images"]["hr"]}
    services["edge"]["volumes"] = [str(configuration) + ":/etc/caddy/Caddyfile:ro"]
    override = directory / "rollback.compose.json"
    override.write_text(json.dumps({"services": services}))
    run([*compose, "down", "--remove-orphans"], app)
    run(
        [
            *compose,
            "-f",
            str(override),
            "up",
            "-d",
            "--no-build",
            "--wait",
            "--wait-timeout",
            "60",
        ],
        app,
    )


def snapshot(action, compose, app):
    """停止した通常DBだけを扱い、復元候補は一時DBで制約/版を検証する."""
    directory = build_directory(app)
    path = directory / "workforce.dump"
    if action == "restore" and (
        not path.is_file() or path.stat().st_size > 32 * 1024 * 1024
    ):
        raise RuntimeError("A bounded backup file is required")
    run([*compose, "up", "-d", "--wait", "db"], app)
    try:
        if action == "backup":
            data = run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "db",
                    "pg_dump",
                    "-U",
                    "postgres",
                    "-d",
                    "workforce",
                    "-Fc",
                    "--no-owner",
                    "--no-privileges",
                ],
                app,
            )
            path.write_bytes(data)
            path.chmod(0o600)
            return
        data = path.read_bytes()
        staging = "restore_check_" + secrets.token_hex(6)
        run([*compose, "exec", "-T", "db", "createdb", "-U", "postgres", staging], app)
        try:
            run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "db",
                    "pg_restore",
                    "-U",
                    "postgres",
                    "-d",
                    staging,
                    "--single-transaction",
                    "--no-owner",
                    "--no-privileges",
                ],
                app,
                data=data,
            )
            expected = hashlib.sha256(
                (app / "migrations/0001_workforce.sql").read_bytes()
            ).hexdigest()
            if db_digest(compose, app, staging) != expected:
                raise RuntimeError("Backup migration is incompatible")
            run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "db",
                    "pg_restore",
                    "-U",
                    "postgres",
                    "-d",
                    "workforce",
                    "--clean",
                    "--if-exists",
                    "--single-transaction",
                    "--no-owner",
                    "--no-privileges",
                ],
                app,
                data=data,
            )
        finally:
            run(
                [*compose, "exec", "-T", "db", "dropdb", "-U", "postgres", staging], app
            )
    finally:
        run([*compose, "down", "--remove-orphans"], app)


def public_smoke():
    """公開入口のhealth/loginと未認証の勤怠拒否だけを確認する."""
    for path, status in (("/health", 200), ("/login", 200), ("/attendance", 401)):
        connection = HTTPConnection("127.0.0.1", 18004, timeout=5)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            if response.status != status:
                raise RuntimeError("Public HTTP smoke failed")
            response.read(65536)
        finally:
            connection.close()


def execute(action, compose, app):
    """labctlからlock済み/他教材停止確認済みの専用操作だけを受ける."""
    if action == "checkpoint":
        checkpoint(compose, app)
    elif action == "rollback":
        rollback(compose, app)
    elif action in {"backup", "restore"}:
        snapshot(action, compose, app)
    elif action == "inspect":
        output = run(
            [*compose, "exec", "-T", "hr", "python", "-m", "workforce.cli", "inspect"],
            app,
        )
        print(output.decode().strip())
    elif action == "smoke":
        public_smoke()
    else:
        raise RuntimeError("Unsupported service lifecycle action")
