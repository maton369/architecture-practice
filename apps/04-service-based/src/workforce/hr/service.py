"""社員のCRUD/退職を担当し、共有DBの社員行lockで勤怠と順序付ける."""

import re
from typing import Literal

from psycopg import Connection
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ConfigDict

from workforce.common.contracts import Actor, Rejected, label
from workforce.common.db import Database, Row
from workforce.common.query import Query


class Employee(BaseModel):
    """DBの動的なrowを検証して、業務値を型付きで返す."""

    model_config = ConfigDict(strict=True)
    local_id: int
    number: str
    name: str
    department: str
    status: Literal["active", "retired"]
    archived: bool
    version: int


def locked_employee(conn: Connection[Row], actor: Actor, local_id: int) -> Employee:
    """HRの更新前に自社の社員をlockし、他社の存在を示さない."""
    row = conn.execute(
        "SELECT local_id, number, name, department, status, archived, version "
        "FROM employees WHERE tenant_id = %s AND local_id = %s FOR UPDATE",
        (actor.tenant, local_id),
    ).fetchone()
    if row is None:
        raise Rejected(404)
    return Employee.model_validate(row)


class HR:
    """HRだけがemployeesを書き、退職時だけattendanceの未終了を参照する."""

    def __init__(self, database: Database) -> None:
        """同じDBへのpoolを受け取り、他serviceを呼出し先に持たない."""
        self.db = database

    def search(self, actor: Actor, query: Query) -> tuple[list[Employee], int]:
        """検索条件とtenantを別に適用し、上限と安定順をDB取得時に守る."""
        if query.sort not in {"id_asc", "id_desc", "name_asc", "name_desc"}:
            raise Rejected(400)
        if query.status not in {"", "active", "retired"}:
            raise Rejected(400)
        values = (
            actor.tenant,
            query.q,
            query.department,
            query.department,
            query.status,
            query.status,
            query.hidden,
        )
        with self.db.connection() as conn:
            count = conn.execute(
                "SELECT count(*) AS n FROM employees WHERE tenant_id = %s "
                "AND strpos(name, %s) > 0 AND (%s = '' OR department = %s) "
                "AND (%s = '' OR status = %s) AND (%s OR NOT archived)",
                values,
            ).fetchone()
            rows = conn.execute(
                "SELECT local_id, number, name, department, status, archived, version "
                "FROM employees WHERE tenant_id = %s "
                "AND strpos(name, %s) > 0 AND (%s = '' OR department = %s) "
                "AND (%s = '' OR status = %s) AND (%s OR NOT archived) "
                "ORDER BY CASE WHEN %s = 'name_asc' THEN name END ASC, "
                "CASE WHEN %s = 'name_desc' THEN name END DESC, "
                "CASE WHEN %s = 'id_desc' THEN local_id END DESC, local_id ASC "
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
            return [Employee.model_validate(row) for row in rows], int(
                count["n"]
            ) if count else 0

    def detail(self, actor: Actor, local_id: int) -> Employee:
        """tenant条件付きで必要な社員項目だけを取得する."""
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT local_id, number, name, department, status, archived, version "
                "FROM employees WHERE tenant_id = %s AND local_id = %s",
                (actor.tenant, local_id),
            ).fetchone()
            if row is None:
                raise Rejected(404)
            return Employee.model_validate(row)

    def create(self, actor: Actor, number: str, name: str, department: str) -> Employee:
        """tenant別のID割当と100件上限を同じTxで守って登録する."""
        actor.require_write()
        if re.fullmatch(r"[A-Za-z0-9-]{1,20}", number) is None:
            raise Rejected(400)
        name, department = label(name, 100), label(department, 80)
        try:
            with self.db.connection() as conn:
                conn.execute(
                    "SELECT pg_advisory_xact_lock(404, %s)", (ord(actor.tenant),)
                )
                state = conn.execute(
                    "SELECT count(*) AS n, coalesce(max(local_id), 0) + 1 AS next "
                    "FROM employees WHERE tenant_id = %s",
                    (actor.tenant,),
                ).fetchone()
                if state is None or state["n"] >= 100:
                    raise Rejected(409)
                row = conn.execute(
                    "INSERT INTO employees (tenant_id, local_id, number, name, department) "
                    "VALUES (%s, %s, %s, %s, %s) "
                    "RETURNING local_id, number, name, department, status, archived, version",
                    (actor.tenant, state["next"], number, name, department),
                ).fetchone()
                return Employee.model_validate(row)
        except UniqueViolation as exc:
            raise Rejected(409) from exc

    def edit(
        self, actor: Actor, local_id: int, version: int, name: str, department: str
    ) -> Employee:
        """期待versionを照合し、社員番号と所属tenantを変えずに編集する."""
        actor.require_write()
        name, department = label(name, 100), label(department, 80)
        with self.db.connection() as conn:
            employee = locked_employee(conn, actor, local_id)
            if employee.version != version or employee.archived:
                raise Rejected(409)
            row = conn.execute(
                "UPDATE employees SET name = %s, department = %s, version = version + 1 "
                "WHERE tenant_id = %s AND local_id = %s "
                "RETURNING local_id, number, name, department, status, archived, version",
                (name, department, actor.tenant, local_id),
            ).fetchone()
            return Employee.model_validate(row)

    def retire(self, actor: Actor, local_id: int, version: int) -> Employee:
        """出勤と同じ社員行を先にlockし、未終了があれば退職を拒否する."""
        return self._transition(actor, local_id, version, archive=False)

    def archive(self, actor: Actor, local_id: int, version: int) -> Employee:
        """退職した社員だけを論理削除し、番号と履歴の関連を残す."""
        return self._transition(actor, local_id, version, archive=True)

    def _transition(
        self, actor: Actor, local_id: int, version: int, *, archive: bool
    ) -> Employee:
        """状態と未終了の確認から更新まで、社員lockを解放しない."""
        actor.require_write()
        with self.db.connection() as conn:
            employee = locked_employee(conn, actor, local_id)
            if employee.version != version or employee.archived:
                raise Rejected(409)
            if archive != (employee.status == "retired"):
                raise Rejected(409)
            opened = conn.execute(
                "SELECT 1 FROM attendance "
                "WHERE tenant_id = %s AND employee_id = %s AND ended_at IS NULL",
                (actor.tenant, local_id),
            ).fetchone()
            if opened is not None:
                raise Rejected(409)
            row = conn.execute(
                "UPDATE employees SET status = 'retired', archived = %s, "
                "version = version + 1 WHERE tenant_id = %s AND local_id = %s "
                "RETURNING local_id, number, name, department, status, archived, version",
                (archive, actor.tenant, local_id),
            ).fetchone()
            return Employee.model_validate(row)
