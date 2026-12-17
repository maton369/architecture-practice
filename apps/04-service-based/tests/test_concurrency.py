"""独立pool接続で二重出勤・退職競合とTx rollbackを確認する."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg
import pytest

from workforce.attendance.service import Attendance
from workforce.common.contracts import Actor, Rejected
from workforce.common.db import Database
from workforce.hr.service import HR

ACTOR = Actor("A", "a-editor", "editor")


def compete(first: Callable[[], object], second: Callable[[], object]) -> list[int]:
    """sleepによる順序付けをせず、2本のthreadを同時に業務入口へ進める."""
    barrier = Barrier(2)

    def run(action: Callable[[], object]) -> int:
        """想定した業務拒否だけをstatusにし、予期せぬ例外は親へ伝える."""
        barrier.wait(timeout=3)
        try:
            action()
        except Rejected as exc:
            return exc.status
        return 200

    with ThreadPoolExecutor(max_workers=2) as executor:
        tasks = [executor.submit(run, action) for action in (first, second)]
        return sorted(task.result(timeout=8) for task in tasks)


def test_concurrent_clock_in(database: Database) -> None:
    """別接続から同じ社員へ出勤しても未終了は一件だけとなる."""
    attendance = Attendance(database)
    assert compete(
        lambda: attendance.clock_in(ACTOR, 1),
        lambda: attendance.clock_in(ACTOR, 1),
    ) == [200, 409]


@pytest.mark.parametrize("employee", [1, 2, 3, 4])
def test_retirement_and_clock_in_are_serialized(
    database: Database, employee: int
) -> None:
    """退職と出勤の片方だけを確定し、退職した社員に未終了を残さない."""
    hr, attendance = HR(database), Attendance(database)
    assert compete(
        lambda: hr.retire(ACTOR, employee, 1),
        lambda: attendance.clock_in(ACTOR, employee),
    ) == [200, 409]
    with database.connection() as conn:
        assert conn.execute(
            "SELECT count(*) AS n FROM employees AS e JOIN attendance AS a "
            "ON e.tenant_id = a.tenant_id AND e.local_id = a.employee_id "
            "WHERE e.status = 'retired' AND a.ended_at IS NULL"
        ).fetchone() == {"n": 0}


def test_failed_insert_rolls_back_and_connection_recovers(database: Database) -> None:
    """専用schemaだけへ故障制約を入れ、失敗のrollbackと解除後の回復を確認する."""
    with database.connection() as conn:
        conn.execute(
            "ALTER TABLE attendance ADD CONSTRAINT test_fault "
            "CHECK (started_at < '2020-01-01T00:00:00Z'::timestamptz) NOT VALID"
        )
    with pytest.raises(psycopg.errors.CheckViolation):
        Attendance(database).clock_in(ACTOR, 1)
    with database.connection() as conn:
        assert conn.execute(
            "SELECT count(*) AS n FROM attendance WHERE ended_at IS NULL"
        ).fetchone() == {"n": 0}
        conn.execute("ALTER TABLE attendance DROP CONSTRAINT test_fault")
    assert Attendance(database).clock_in(ACTOR, 1).ended_at is None
