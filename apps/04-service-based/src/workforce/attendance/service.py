"""共有社員行→打刻行の順にlockし、出退勤・訂正・無効化を一つのTxで確定する."""

from datetime import UTC, datetime, timedelta

from psycopg import Connection
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ConfigDict

from workforce.common.contracts import Actor, Rejected
from workforce.common.db import Database, Row
from workforce.common.query import Query


class Entry(BaseModel):
    """打刻の保存結果を検証し、UTCの瞬間とversionを返す."""

    model_config = ConfigDict(strict=True)
    local_id: int
    employee_id: int
    started_at: datetime
    ended_at: datetime | None
    voided: bool
    version: int


def lock_employee(conn: Connection[Row], actor: Actor, local_id: int) -> Row:
    """人事APIを呼ばず共有社員をlockする。列変更の結合はこのSQLにも現れる."""
    row = conn.execute(
        "SELECT status, archived FROM employees "
        "WHERE tenant_id = %s AND local_id = %s FOR UPDATE",
        (actor.tenant, local_id),
    ).fetchone()
    if row is None:
        raise Rejected(404)
    return row


class Attendance:
    """Attendanceだけが打刻を書き、社員は参照/lockに限定する."""

    def __init__(self, database: Database) -> None:
        """HRとは独立した起動単位からpoolを渡す."""
        self.db = database

    def search(self, actor: Actor, query: Query) -> tuple[list[Entry], int]:
        """共有employeesを照会し、日付/社員/部署と自社条件をDBで絞り込む."""
        if query.sort not in {"id_asc", "id_desc", "date_asc", "date_desc"}:
            raise Rejected(400)
        if query.status not in {"", "open", "closed"}:
            raise Rejected(400)
        start, end = query.day_bounds()
        values = (
            actor.tenant,
            query.q,
            query.department,
            query.department,
            query.employee_id,
            query.employee_id,
            query.status,
            query.status,
            query.status,
            query.hidden,
            start,
            start,
            end,
            end,
        )
        with self.db.connection() as conn:
            count = conn.execute(
                "SELECT count(*) AS n FROM attendance AS a JOIN employees AS e "
                "ON a.tenant_id = e.tenant_id AND a.employee_id = e.local_id "
                "WHERE a.tenant_id = %s AND strpos(e.name, %s) > 0 "
                "AND (%s = '' OR e.department = %s) AND (%s = 0 OR a.employee_id = %s) "
                "AND (%s = '' OR (%s = 'open' AND a.ended_at IS NULL) "
                "OR (%s = 'closed' AND a.ended_at IS NOT NULL)) "
                "AND (%s OR NOT a.voided) "
                "AND (%s::timestamptz IS NULL OR a.started_at >= %s) "
                "AND (%s::timestamptz IS NULL OR a.started_at < %s)",
                values,
            ).fetchone()
            rows = conn.execute(
                "SELECT a.local_id, a.employee_id, a.started_at, a.ended_at, a.voided, a.version "
                "FROM attendance AS a JOIN employees AS e "
                "ON a.tenant_id = e.tenant_id AND a.employee_id = e.local_id "
                "WHERE a.tenant_id = %s AND strpos(e.name, %s) > 0 "
                "AND (%s = '' OR e.department = %s) AND (%s = 0 OR a.employee_id = %s) "
                "AND (%s = '' OR (%s = 'open' AND a.ended_at IS NULL) "
                "OR (%s = 'closed' AND a.ended_at IS NOT NULL)) "
                "AND (%s OR NOT a.voided) "
                "AND (%s::timestamptz IS NULL OR a.started_at >= %s) "
                "AND (%s::timestamptz IS NULL OR a.started_at < %s) "
                "ORDER BY CASE WHEN %s = 'date_asc' THEN a.started_at END ASC, "
                "CASE WHEN %s = 'date_desc' THEN a.started_at END DESC, "
                "CASE WHEN %s = 'id_desc' THEN a.local_id END DESC, a.local_id ASC "
                "LIMIT %s OFFSET %s",
                (
                    *values,
                    query.sort,
                    query.sort,
                    query.sort,
                    query.size,
                    (query.page - 1) * query.size,
                ),
            ).fetchall()
            return [Entry.model_validate(row) for row in rows], int(
                count["n"]
            ) if count else 0

    def detail(self, actor: Actor, local_id: int) -> Entry:
        """自社の打刻だけを、無効化後も詳細照会できるようにする."""
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT local_id, employee_id, started_at, ended_at, voided, version "
                "FROM attendance WHERE tenant_id = %s AND local_id = %s",
                (actor.tenant, local_id),
            ).fetchone()
            if row is None:
                raise Rejected(404)
            return Entry.model_validate(row)

    def clock_in(self, actor: Actor, employee_id: int) -> Entry:
        """在籍状態の確認から作成まで社員行lockを持ち、二重出勤は409にする."""
        actor.require_write()
        try:
            with self.db.connection() as conn:
                employee = lock_employee(conn, actor, employee_id)
                if employee["status"] != "active" or employee["archived"]:
                    raise Rejected(409)
                conn.execute(
                    "SELECT pg_advisory_xact_lock(404, %s)", (ord(actor.tenant),)
                )
                row = conn.execute(
                    "INSERT INTO attendance (tenant_id, local_id, employee_id, started_at) "
                    "SELECT %s, coalesce(max(local_id), 0) + 1, %s, %s "
                    "FROM attendance WHERE tenant_id = %s "
                    "RETURNING local_id, employee_id, started_at, ended_at, voided, version",
                    (actor.tenant, employee_id, datetime.now(UTC), actor.tenant),
                ).fetchone()
                return Entry.model_validate(row)
        except UniqueViolation as exc:
            raise Rejected(409) from exc

    def clock_out(self, actor: Actor, local_id: int, version: int) -> Entry:
        """未終了だけを閉じ、開始前や24時間超の区間を拒否する."""
        return self._change(actor, local_id, version, "out")

    def void(self, actor: Actor, local_id: int, version: int) -> Entry:
        """終了した履歴を無効化し、物理削除で社員との関連を失わない."""
        return self._change(actor, local_id, version, "void")

    def correct(
        self,
        actor: Actor,
        local_id: int,
        version: int,
        started: datetime,
        ended: datetime,
    ) -> Entry:
        """終了済みの時刻だけを、timezone付きの24時間以内へ訂正する."""
        return self._change(actor, local_id, version, "correct", started, ended)

    def _change(
        self,
        actor: Actor,
        local_id: int,
        version: int,
        operation: str,
        started: datetime | None = None,
        ended: datetime | None = None,
    ) -> Entry:
        """社員→打刻をlockし、状態/version/区間を再照合してから更新する."""
        actor.require_write()
        with self.db.connection() as conn:
            # 初回読取で社員IDだけを得て、lock後に打刻の状態を必ず再照合する。
            current = conn.execute(
                "SELECT employee_id FROM attendance WHERE tenant_id = %s AND local_id = %s",
                (actor.tenant, local_id),
            ).fetchone()
            if current is None:
                raise Rejected(404)
            lock_employee(conn, actor, current["employee_id"])
            row = conn.execute(
                "SELECT local_id, employee_id, started_at, ended_at, voided, version "
                "FROM attendance WHERE tenant_id = %s AND local_id = %s FOR UPDATE",
                (actor.tenant, local_id),
            ).fetchone()
            entry = Entry.model_validate(row)
            if entry.version != version or entry.voided:
                raise Rejected(409)
            if (operation == "out") != (entry.ended_at is None):
                raise Rejected(409)
            begin = started if operation == "correct" else entry.started_at
            finish = ended if operation == "correct" else entry.ended_at
            if operation == "out":
                finish = datetime.now(UTC)
            if (
                begin is None
                or finish is None
                or begin.utcoffset() is None
                or finish.utcoffset() is None
                or not timedelta(0) < finish - begin <= timedelta(hours=24)
            ):
                raise Rejected(409)
            updated = conn.execute(
                "UPDATE attendance SET started_at = %s, ended_at = %s, voided = %s, "
                "version = version + 1 WHERE tenant_id = %s AND local_id = %s "
                "RETURNING local_id, employee_id, started_at, ended_at, voided, version",
                (begin, finish, operation == "void", actor.tenant, local_id),
            ).fetchone()
            return Entry.model_validate(updated)
