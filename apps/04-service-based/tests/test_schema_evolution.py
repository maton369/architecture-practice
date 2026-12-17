"""共有schemaの非互換変更と互換viewを、通常DBへ触らず実PGで体験する."""

import psycopg
import pytest

from workforce.attendance.service import Attendance
from workforce.common.contracts import Actor
from workforce.common.db import Database
from workforce.common.query import Query
from workforce.hr.service import HR

ACTOR = Actor("A", "a-editor", "editor")


def test_shared_column_change_and_expand_contract(database: Database) -> None:
    """列名変更が両serviceを壊すことと、view経由の旧reader/writer互換を確認する."""
    hr, attendance = HR(database), Attendance(database)
    with database.connection() as conn:
        conn.execute("ALTER TABLE employees RENAME COLUMN name TO display_name")
    with pytest.raises(psycopg.errors.UndefinedColumn):
        hr.detail(ACTOR, 1)
    with pytest.raises(psycopg.errors.UndefinedColumn):
        attendance.search(ACTOR, Query())
    # expand: 旧契約名をviewで残し、新しいreaderはbaseの新列を読む。
    with database.connection() as conn:
        conn.execute("ALTER TABLE employees RENAME TO employees_v2")
        conn.execute(
            "CREATE VIEW employees AS SELECT tenant_id, local_id, number, "
            "display_name AS name, department, status, archived, version FROM employees_v2"
        )
    assert hr.detail(ACTOR, 1).name == "会社Aの社員01"
    assert attendance.search(ACTOR, Query())[1] == 3
    hr.edit(ACTOR, 1, 1, "互換更新", "開発")
    with database.connection() as conn:
        assert conn.execute(
            "SELECT display_name FROM employees_v2 WHERE tenant_id = %s AND local_id = %s",
            ("A", 1),
        ).fetchone() == {"display_name": "互換更新"}
        # contractの時期を誤ると旧readerが使えない。サービスを一つ止めてもDB契約は消えない。
        conn.execute("DROP VIEW employees")
    with pytest.raises(psycopg.errors.UndefinedTable):
        hr.detail(ACTOR, 1)
    with database.connection() as conn:
        conn.execute("ALTER TABLE employees_v2 RENAME TO employees")
        conn.execute("ALTER TABLE employees RENAME COLUMN display_name TO name")
    assert hr.detail(ACTOR, 1).name == "互換更新"
    assert attendance.search(ACTOR, Query())[1] == 3
