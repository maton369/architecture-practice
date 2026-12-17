"""固定migration・冪等seed・上限付き接続poolを担当する.

HR/Attendanceは同じschemaへ別poolで接続する。connectionのcontextはTx終了と
pool返却まで所有し、同期DB処理をHTTPのasync経路へ直接持ち込まない。
"""

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

Row = dict[str, Any]
MIGRATION = Path(__file__).resolve().parents[3] / "migrations/0001_workforce.sql"


class Database:
    """同じschemaへの接続を最大4本にし、待ち時間とlock時間を有限にする."""

    def __init__(self, dsn: str, *, schema: str = "public") -> None:
        """server側で決めたschemaだけを接続時に設定し、Tx中へ持ち越さない."""
        if not schema.isidentifier():
            raise ValueError("Invalid schema")
        self.schema = schema
        self.pool: ConnectionPool[Connection[Row]] = ConnectionPool(
            dsn,
            kwargs={
                "row_factory": dict_row,
                "autocommit": True,
                "options": "-c statement_timeout=3000 -c lock_timeout=1000",
            },
            min_size=1,
            max_size=4,
            timeout=2,
            open=False,
            configure=self._configure,
        )
        self.pool.open(wait=True, timeout=5)

    def _configure(self, conn: Connection[Row]) -> None:
        """識別子の連結をせず、内部のschema名をsession設定の値として渡す."""
        conn.execute("SELECT set_config('search_path', %s, false)", (self.schema,))

    @contextmanager
    def connection(self) -> Iterator[Connection[Row]]:
        """成功時commit・失敗時rollbackしてから接続をpoolへ戻す."""
        with self.pool.connection() as conn, conn.transaction():
            yield conn

    def close(self) -> None:
        """停止時とtestのfinallyからpoolの接続とworkerを閉じる."""
        self.pool.close()

    def initialize(self) -> None:
        """初期化だけを直列化し、適用済みSQLの書換えをdigestで拒否する."""
        content = MIGRATION.read_text()
        digest = hashlib.sha256(content.encode()).hexdigest()
        with self.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(404, 0)")
            exists = conn.execute(
                "SELECT to_regclass('schema_migrations') AS relation"
            ).fetchone()
            if exists is None or exists["relation"] is None:
                # 固定pathの版付きDDLのみ。利用者のSQLや任意pathを受け取る経路ではない。
                conn.execute(content, prepare=False)
                conn.execute(
                    "INSERT INTO schema_migrations (version, digest) VALUES (1, %s)",
                    (digest,),
                )
            else:
                record = conn.execute(
                    "SELECT digest FROM schema_migrations WHERE version = 1"
                ).fetchone()
                if record != {"digest": digest}:
                    raise ValueError("Migration version or digest mismatch")
            self._seed(conn)

    def _seed(self, conn: Connection[Row]) -> None:
        """衝突IDと他社専用IDを作り、再起動で編集やpasswordを戻さない."""
        for tenant, exclusive in (("A", 91), ("B", 92)):
            for role in ("editor", "viewer"):
                username = tenant.lower() + "-" + role
                conn.execute(
                    "INSERT INTO users (username) VALUES (%s) ON CONFLICT DO NOTHING",
                    (username,),
                )
                conn.execute(
                    "INSERT INTO memberships (username, tenant_id, role) "
                    "VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                    (username, tenant, role),
                )
            for local_id in [*range(1, 26), exclusive]:
                conn.execute(
                    "INSERT INTO employees "
                    "(tenant_id, local_id, number, name, department) "
                    "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                    (
                        tenant,
                        local_id,
                        f"EMP-{local_id}",
                        f"会社{tenant}の社員{local_id:02}",
                        "開発" if local_id % 2 else "総務",
                    ),
                )
            for local_id in (1, 2, exclusive):
                start = datetime(2026, 12, 17, 0, local_id % 60, tzinfo=UTC)
                conn.execute(
                    "INSERT INTO attendance "
                    "(tenant_id, local_id, employee_id, started_at, ended_at) "
                    "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                    (tenant, local_id, 1, start, start + timedelta(hours=8)),
                )
