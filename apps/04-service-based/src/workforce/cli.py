"""Docker内の構築・起動・対話認証・安全な件数確認を担当する.

通常運用のpasswordを引数/環境変数へ渡さず、DB接続情報はCompose secretから読む。
schemaの作成はbootstrapだけ、HTTP processは非ownerのruntime roleを使う。
"""

import argparse
import getpass
import json
import logging
import os
import secrets
import sys
from pathlib import Path
from urllib.request import urlopen

import psycopg
import uvicorn
from psycopg import ClientCursor
from psycopg_pool import PoolTimeout

from workforce.common.db import Database
from workforce.common.identity import Identity


def connection_string(*, admin: bool = False) -> str:
    """固定のDB名/roleとsecret fileを使い、DSNやpasswordを出力しない."""
    filename = "db_admin" if admin else "db_app"
    password = (Path("/run/secrets") / filename).read_text().strip()
    return psycopg.conninfo.make_conninfo(
        host="db",
        dbname="workforce",
        user="postgres" if admin else "workforce_app",
        password=password,
        connect_timeout=3,
    )


def generate_secrets() -> None:
    """初回だけ生成し、既存volumeに対応するDB資格情報を再発行しない."""
    directory = Path(".data/secrets")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if directory.is_symlink():
        raise ValueError("Refusing symlink")
    for name in ("db_admin", "db_app"):
        path = directory / name
        if path.is_symlink():
            raise ValueError("Refusing symlink")
        if path.exists():
            continue
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as file:
            file.write(secrets.token_urlsafe(32))


def migrate() -> None:
    """bootstrapのowner接続だけでschema/seedと非owner runtime roleを準備する."""
    admin = connection_string(admin=True)
    password = Path("/run/secrets/db_app").read_text().strip()
    with psycopg.connect(admin) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = 'workforce_app'"
        ).fetchone()
        # PostgreSQLのutility DDLへはClientCursorの値バインドを使い、手製escapeをしない。
        with ClientCursor(conn) as cursor:
            if exists:
                cursor.execute("ALTER ROLE workforce_app PASSWORD %s", (password,))
            else:
                cursor.execute(
                    "CREATE ROLE workforce_app LOGIN PASSWORD %s", (password,)
                )
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    database = Database(admin)
    try:
        database.initialize()
        with database.connection() as conn:
            conn.execute("GRANT USAGE ON SCHEMA public TO workforce_app")
            conn.execute(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON "
                "users, memberships, sessions, employees, attendance TO workforce_app"
            )
    finally:
        database.close()


def initialize_auth(database: Database) -> None:
    """TTYの非表示入力だけを受け取り、HTTP routeへpassword初期化を公開しない."""
    if not sys.stdin.isatty():
        raise ValueError("Interactive terminal required")
    auth = Identity(database)
    for username in ("a-editor", "a-viewer", "b-editor", "b-viewer"):
        password = getpass.getpass(username + " password: ")
        auth.set_password(username, password)


def inspect(database: Database) -> None:
    """hashやsession値を読み出さず、schema/fixture/初期化済み件数だけを表示する."""
    with database.connection() as conn:
        employees = conn.execute("SELECT count(*) AS n FROM employees").fetchone()
        entries = conn.execute("SELECT count(*) AS n FROM attendance").fetchone()
        initialized = conn.execute(
            "SELECT count(*) AS n FROM users WHERE password_hash IS NOT NULL"
        ).fetchone()
    sys.stdout.write(
        json.dumps(
            {
                "employees": employees,
                "attendance": entries,
                "initialized_accounts": initialized,
            }
        )
        + "\n"
    )


def main() -> int:
    """固定modeをdispatchし、接続/入力の詳細を公開エラーへ含めない."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode",
        choices=["serve", "migrate", "secrets", "init-auth", "health", "inspect"],
    )
    parser.add_argument("service", choices=["hr", "attendance"], nargs="?")
    args = parser.parse_args()
    try:
        if args.mode == "secrets":
            generate_secrets()
            return 0
        if args.mode == "health":
            with urlopen("http://127.0.0.1:8080/health", timeout=3) as response:
                return 0 if response.status == 200 else 1
        if args.mode == "migrate":
            migrate()
            return 0
        logging.basicConfig(level=logging.INFO, format="%(message)s")
        database = Database(connection_string())
        try:
            if args.mode == "init-auth":
                initialize_auth(database)
            elif args.mode == "inspect":
                inspect(database)
            elif args.service == "hr":
                from workforce.hr.app import create_app

                uvicorn.run(
                    create_app(database), host="0.0.0.0", port=8080, access_log=False
                )
            elif args.service == "attendance":
                from workforce.attendance.app import create_app as attendance_app

                uvicorn.run(
                    attendance_app(database),
                    host="0.0.0.0",
                    port=8080,
                    access_log=False,
                )
            else:
                raise ValueError("Service required")
        finally:
            database.close()
        return 0
    except (ValueError, OSError, psycopg.Error, PoolTimeout):
        sys.stderr.write("Operation failed; check the service state and input.\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
