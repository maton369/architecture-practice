"""実PostgreSQLの制約・再起動・接続返却を確認する."""

import psycopg
import pytest

from workforce.common.db import Database


def test_migration_and_seed_are_repeatable(database: Database) -> None:
    """再初期化で編集とschema版を壊さず、passwordの初期値はNULLにする."""
    with database.connection() as conn:
        conn.execute(
            "UPDATE employees SET name = %s WHERE tenant_id = %s AND local_id = %s",
            ("編集済み", "A", 1),
        )
    database.initialize()
    with database.connection() as conn:
        employee = conn.execute(
            "SELECT name FROM employees WHERE tenant_id = %s AND local_id = %s",
            ("A", 1),
        ).fetchone()
        assert employee is not None and employee["name"] == "編集済み"
        assert conn.execute(
            "SELECT count(*) AS n FROM users WHERE password_hash IS NOT NULL"
        ).fetchone() == {"n": 0}
        assert conn.execute("SELECT count(*) AS n FROM employees").fetchone() == {
            "n": 52
        }


@pytest.mark.parametrize(
    ("tenant", "employee", "ended", "error"),
    [
        ("B", 91, "2026-12-17T02:00:00Z", psycopg.errors.ForeignKeyViolation),
        ("A", 1, "2026-12-17T00:00:00Z", psycopg.errors.CheckViolation),
    ],
)
def test_storage_rejects_invalid_relations_and_time(
    database: Database,
    tenant: str,
    employee: int,
    ended: str,
    error: type[psycopg.Error],
) -> None:
    """別店舗の専用社員と逆転した時刻区間を、実DBの制約で拒否する."""
    with database.connection() as conn, pytest.raises(error), conn.transaction():
        conn.execute(
            "INSERT INTO attendance "
            "(tenant_id, local_id, employee_id, started_at, ended_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            (tenant, 80, employee, "2026-12-17T01:00:00Z", ended),
        )


def test_partial_index_prevents_two_open_entries(database: Database) -> None:
    """同じ社員の未終了は一件だけで、他店舗の同じIDは独立する."""
    with database.connection() as conn:
        for tenant in ("A", "B"):
            conn.execute(
                "INSERT INTO attendance "
                "(tenant_id, local_id, employee_id, started_at) "
                "VALUES (%s, %s, %s, %s)",
                (tenant, 80, 1, "2026-12-17T01:00:00Z"),
            )
        with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
            conn.execute(
                "INSERT INTO attendance "
                "(tenant_id, local_id, employee_id, started_at) "
                "VALUES (%s, %s, %s, %s)",
                ("A", 81, 1, "2026-12-17T02:00:00Z"),
            )
